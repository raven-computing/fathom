# Copyright (C) 2026 Raven Computing
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
"""HTTP-controller-specific utilities and CherryPy tools.

Provides the `@fathom_client_request` and `@fathom_server_response` decorators
which handle the serialization and deserialization of HTTP-based client
requests and server responses. Therefore, when applying these decorators on
a controller method provides that method with an already
ready-to-use `ClientRequest` object as an argument. In return, the controller
method should return a `ServerResponse` object, which then gets automatically
serialized into the used HTTP format.
Validation is performed by the decorators.
"""

import urllib.parse

from functools import wraps
from pathlib import Path
from typing import Union, Final

import cherrypy

from raven.fathom.base import MethodHTTP, StatusHTTP
from raven.fathom.base import Interaction, ServerResponse
from raven.fathom.base import RequestParcelJSON, ResponseParcelJSON
from raven.fathom.base import ParcelEncodingException, ParcelDecodingException
from raven.fathom.base import HTTPDecodeException
from raven.fathom.base import ResponseStatusHTTP
from raven.fathom.server.core.logging import Logger
from raven.fathom.server.datastore import DatabaseManager
from raven.fathom.server.core.parcel import ParcelValidatorJSON
from raven.fathom.server.core.parcel import ParcelValidationException
from raven.fathom.server.schemas import SchemaLoaderJSON
from raven.fathom.server.net.http.auth import decode_client_auth_header


LOG = Logger.get()

STATIC_DIRECTORY_REDIRECT_CONFIG_PREFIX: Final[str] = (
    "tools.fathom_staticdir_redirect"
)

_INTERACTION_CONTENT_TYPE: Final[str] = "application/json"


def _exec_transactional(controller_method, *args, **kwargs):
    with DatabaseManager().get_database():
        http_response = controller_method(*args, **kwargs)
        if isinstance(http_response, ResponseStatusHTTP):
            raise cherrypy.HTTPError(
                http_response.code, http_response.reason
            )

        return http_response


def expose(methods: Union[MethodHTTP, list[MethodHTTP]]):
    """Decorator to expose a controller method as an HTTP endpoint.

    The decorated controller method will be wrapped in a database context
    (open connection and new transaction) and will be exposed as
    an HTTP endpoint with the specified allowed methods.

    Args:
        methods: The HTTP method(s) to allow for the endpoint.
            Either as a single `MethodHTTP` or a `list` of `MethodHTTP`.
    """
    def decorator(controller_method):
        @cherrypy.tools.allow(methods=methods) # type: ignore
        @wraps(controller_method)
        def wrapper(*args, **kwargs):
            try:
                return _exec_transactional(controller_method, *args, **kwargs)
            except cherrypy.HTTPError:
                raise
            except Exception as ex:
                LOG.e(
                    "An unhandled error has occurred "
                    "while processing a request"
                )
                LOG.e(ex)
                raise

        return cherrypy.expose(wrapper)
    return decorator


class _RequestProcessorHTTP(cherrypy.Tool):
    """CherryPy Tool to deserialize a HTTP client request
    into a `ClientRequest` object.
    """

    def __init__(self):
        super().__init__(
            "before_handler",
            self._process,
            name="fathom_request",
            priority=30
        )

    def _process(self):
        request = cherrypy.serving.request
        params = request.params
        request_action = params.get("action")
        action_query = self._get_action_query(request_action)
        try:
            client_authentication = decode_client_auth_header()
            content_type = request.headers.get("Content-Type", "")
            if content_type != _INTERACTION_CONTENT_TYPE:
                LOG.d(
                    "Bad client request: "
                    "Expected an entity of content type application/json "
                    "but found '%s'", content_type
                )
                raise cherrypy.HTTPError(
                    StatusHTTP.UNSUPPORTED_MEDIA_TYPE.code,
                    "Expected an entity of content type application/json"
                )

            body = request.body
            if body is None:
                LOG.d("Bad client request: No request body specified")
                raise cherrypy.HTTPError(
                    StatusHTTP.BAD_REQUEST.code,
                    "Bad request: No request body specified"
                )

            data = body.read()
            client_request = RequestParcelJSON(
                data,
                ParcelValidatorJSON(SchemaLoaderJSON.for_request_schema())
            ).decode()
            client_request.authentication = client_authentication
        except ParcelDecodingException as ex:
            LOG.d("Bad client request: Expected a valid JSON entity")
            LOG.d(ex)
            raise cherrypy.HTTPError(
                StatusHTTP.BAD_REQUEST.code,
                "Bad request: Expected a valid JSON entity"
            )
        except ParcelValidationException as ex:
            LOG.d(
                "Bad client request: "
                "Content validation failed. "
                "The request body does not represent a valid client request"
            )
            LOG.d(ex)
            raise cherrypy.HTTPError(
                StatusHTTP.BAD_REQUEST.code,
                "Bad request: Content validation failed. "
                "The request body does not represent a valid client request"
            )
        except HTTPDecodeException as ex:
            LOG.d("Bad client request: Decode error")
            LOG.d(ex)
            raise cherrypy.HTTPError(
                StatusHTTP.BAD_REQUEST.code,
                "Bad request: Decode error"
            )

        if client_request.action != action_query:
            LOG.d(
                "Bad client request: "
                "Action query paramter does not match "
                "client request body action"
            )
            raise cherrypy.HTTPError(
                StatusHTTP.BAD_REQUEST.code,
                "Bad request: Action query paramter "
                "does not match client request body action"
            )

        del params["action"]
        request.params["request"] = client_request

    def _get_action_query(self, request_action):
        if not request_action:
            raise cherrypy.HTTPError(
                StatusHTTP.BAD_REQUEST.code,
                "Bad request: Expected request action as query parameter"
            )

        try:
            action_query = Interaction(request_action)
        except ValueError:
            raise cherrypy.HTTPError(
                StatusHTTP.BAD_REQUEST.code,
                f"Bad request: Unknown request action '{request_action}'"
            )
        return action_query


def _fathom_handler(*args, **kwargs):
    request = cherrypy.serving.request
    assert hasattr(request, "fathom_inner_handler")
    server_response = request.fathom_inner_handler( # type: ignore
        *args, **kwargs
    )
    if not isinstance(server_response, ServerResponse):
        LOG.e(
            "A controller method has returned a value of an invalid type "
            "in a Fathom interaction. "
            "Return value must be a ServerResponse or ResponseStatusHTTP "
            "object. This is a programming error."
        )
        raise cherrypy.HTTPError(
            StatusHTTP.INTERNAL_SERVER_ERROR.code,
            "Internal server error."
        )

    try:
        response_parcel = ResponseParcelJSON(
            server_response,
            ParcelValidatorJSON(SchemaLoaderJSON.for_response_schema())
        ).encode()
    except ParcelEncodingException as ex:
        LOG.e("An error occurred while encoding server response:")
        LOG.e(ex)
        raise cherrypy.HTTPError(
            StatusHTTP.INTERNAL_SERVER_ERROR.code,
            "An internal server error has occurred."
        )
    except ParcelValidationException as ex:
        LOG.e("An error occurred while validating server response:")
        LOG.e(ex)
        raise cherrypy.HTTPError(
            StatusHTTP.INTERNAL_SERVER_ERROR.code,
            "An internal server error has occurred."
        )

    return response_parcel


class _ResponseProcessorHTTP(cherrypy.Tool):
    """CherryPy Tool to serialize a `ServerResponse` object
    to a HTTP server response.
    """

    def __init__(self):
        super().__init__(
            "before_handler",
            self._process,
            name="fathom_response",
            priority=31
        )

    def _process(self):
        request = cherrypy.serving.request
        response = cherrypy.serving.response
        # request.handler may be set to None by e.g. the caching tool
        # to signal to all components that a response body has already
        # been attached, in which case we don't need to wrap anything.
        if request.handler is None:
            return

        request.fathom_inner_handler = request.handler # type: ignore
        request.handler = _fathom_handler # type: ignore

        response.headers["Content-Type"] = _INTERACTION_CONTENT_TYPE


def _redirect_static_directory_without_trailing_slash(
    directory: str,
    index: str
):
    request = cherrypy.serving.request
    request_path = request.path_info
    if request_path.endswith("/"):
        return

    directory_path = Path(directory).resolve()
    requested_path = directory_path.joinpath(
        *urllib.parse.unquote(request_path).lstrip("/").split("/")
    ).resolve()
    if not requested_path.is_relative_to(directory_path):
        return

    if requested_path.is_dir() and (requested_path / index).is_file():
        location = cherrypy.url(
            request_path + "/",
            request.query_string
        )
        raise cherrypy.HTTPRedirect(
            location,
            status=StatusHTTP.MOVED_PERMANENTLY.code
        )


# Register tools with CherryPy
cherrypy.tools.fathom_request = _RequestProcessorHTTP()
cherrypy.tools.fathom_response = _ResponseProcessorHTTP()
cherrypy.tools.fathom_staticdir_redirect = cherrypy.Tool(
    "before_handler",
    _redirect_static_directory_without_trailing_slash,
    priority=55
)

# Expose tools
fathom_client_request = cherrypy.tools.fathom_request # type: ignore
fathom_server_response = cherrypy.tools.fathom_response # type: ignore
input_json = cherrypy.tools.json_in # type: ignore
output_json = cherrypy.tools.json_out # type: ignore

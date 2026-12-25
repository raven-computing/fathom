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
"""Local server health-check command."""

from typing import Final

from raven.fathom.base import ConnectionException
from raven.fathom.base import JSONDecodeException
from raven.fathom.base import RequestHTTP
from raven.fathom.base import URL
from raven.fathom.base import log_stderr
from raven.fathom.base import log_stdout
from raven.fathom.base.context import APPLICATION_NAME
from raven.fathom.server.cli.command import ServerCommand
from raven.fathom.server.cli.status import ExitStatus
from raven.fathom.server.core.config import ConfigurationManager
from raven.fathom.server.core.config import ServerConfiguration
from raven.fathom.server.core.version import Version
from raven.fathom.server.net.defaults import SERVER_ROOT_PATH_V1


_REQUEST_TIMEOUT_MS: Final = 2_000
_WILDCARD_ADDRESSES: Final = frozenset({"0.0.0.0", "*", "::", "[::]"})
_LOOPBACK_ADDRESSES: Final = frozenset(
    {"127.0.0.1", "::1", "[::1]", "localhost"}
)


def _is_loopback_or_wildcard(address: str) -> bool:
    addr = address.strip().lower()
    return addr in _WILDCARD_ADDRESSES or addr in _LOOPBACK_ADDRESSES


class CheckCommand(ServerCommand):
    """Checks that the local server is running this executable's version.

    It verifies the server responds correctly over the public HTTP endpoint.
    """

    def execute(self) -> int:
        expected_version = Version.current()
        if expected_version is None:
            log_stderr(
                "FAILURE: Cannot determine the version of this server runtime."
            )
            return ExitStatus.INTERNAL_ERROR

        config = ConfigurationManager().get_server_config()
        address = config.get_required_value(
            ServerConfiguration.SERVER.ADDRESS_LISTEN
        )
        if not _is_loopback_or_wildcard(address):
            log_stderr(
                f"WARNING: The server is configured to listen on '{address}', "
                "not on localhost. The check command always connects "
                "to localhost and may not reach the server."
            )
            return ExitStatus.NOT_LISTENING_ON_LOOPBACK

        request = self._create_request(config)
        try:
            response = request.send()
        except ConnectionException as error:
            log_stderr(
                f"FAILURE: Could not connect to server: {error}"
            )
            return ExitStatus.FAILURE

        if not response.ok:
            log_stderr(
                f"FAILURE: The server returned HTTP {response.status.code}."
            )
            return ExitStatus.FAILURE

        return self._handle(response, expected_version)

    def _create_request(self, config):
        port = config[ServerConfiguration.SERVER.PORT_LISTEN]
        url = URL(
            f"http://localhost:{port}{SERVER_ROOT_PATH_V1}"
            "/public/server-version"
        )
        request = RequestHTTP.get(url)
        request.set_header("Accept", "application/json")
        request.set_header(
            "User-Agent",
            f"{APPLICATION_NAME}-server/Check-command"
        )
        request.timeout = _REQUEST_TIMEOUT_MS
        request.follow_redirects = False
        request.use_proxy = False
        return request

    def _handle(self, response, expected_version):
        try:
            document = response.get_body_json()
        except JSONDecodeException as error:
            log_stderr(
                f"FAILURE: The version response is invalid: {error}."
            )
            return ExitStatus.FAILURE

        if not isinstance(document, dict):
            log_stderr(
                "FAILURE: The version response is not a JSON object."
            )
            return ExitStatus.FAILURE

        server_version = document.get("serverVersion")
        actual_version = (
            server_version.get("identifier")
            if isinstance(server_version, dict)
            else None
        )
        if (document.get("status") != "OK"
            or actual_version != str(expected_version)
        ):
            log_stderr(
                "FAILURE: The local server is not running "
                "the expected version: "
                f"Expected {expected_version} but received {actual_version!r}"
            )
            return ExitStatus.FAILURE

        log_stdout("OK")
        return ExitStatus.SUCCESS

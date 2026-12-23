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
"""An HTTP-server.

Implements the HTTP-specific server facilities.
It contains a `ServerHTTP` class to create and start a standalone fully-capable
HTTP-server which runs a HTTP-based `ServerApplication` instance to serve the
endpoints provided by the server app component.
"""

import platform
import errno
import threading
import socket

from typing import Optional
from multiprocessing.synchronize import Event

import cherrypy

from raven.fathom.base import SystemEnvironment, OperatingSystem
from raven.fathom.base import Configuration
from raven.fathom.base import URL, InvalidURLException
from raven.fathom.base import ApplicationContext, ApplicationMode
from raven.fathom.server.core.config import ServerConfiguration
from raven.fathom.server.core.logging import ServerLogger
from raven.fathom.server.core.exceptions import FathomServerException
from raven.fathom.server.net.http.application import ServerApplication
from raven.fathom.server.net.http.decorators import (
    STATIC_DIRECTORY_REDIRECT_CONFIG_PREFIX
)


LOG = ServerLogger.get()

_SERVER_HTTP = None


class HTTPServerStartException(FathomServerException):
    """Exception raised when the HTTP server fails to start."""


class CannotBindToPortException(HTTPServerStartException):
    """The server failed to start because the operating system refused the
    server bind to the given port, likely due to insufficient OS-level
    permissions or because the given port is already in use
    by another process.
    """


def _monitor_shutdown_event(server: "ServerHTTP", shutdown_event: Event):
    LOG.log("Listening for shutdown event")
    shutdown_event.wait()
    LOG.log("Shutdown event received")
    server.stop()


class ServerHTTP:
    """The Fathom HTTP server using CherryPy."""

    def __init__(
        self,
        app: ServerApplication,
        config: Optional[Configuration] = None,
        rdy_event: Optional[Event] = None,
        sdn_event: Optional[Event] = None,
    ):
        """Initializes a new `ServerHTTP` instance.

        Args:
            app (ServerApplication): The server application instance to serve.
            config (Configuration): The server configuration to use. An empty
                configuration will be used if none is provided.
            rdy_event (Event): An optional `multiprocessing.synchronize.Event`
                that the server will use to signal when it is ready to accept
                requests.
            sdn_event (Event): An optional `multiprocessing.synchronize.Event`
                that the server will use to listen for shutdown signals.
        """
        config = config or Configuration()
        self._app = app
        self._config = config
        self._address = config.get_required_value(
            ServerConfiguration.SERVER.ADDRESS_LISTEN
        )
        self._port = config.get_required_value(
            ServerConfiguration.SERVER.PORT_LISTEN
        )
        self._event_ready = rdy_event
        self._event_shutdown = sdn_event

    @property
    def address(self) -> str:
        """The hostname or IP address the server listens on, as a `str`."""
        return self._address

    @property
    def port(self) -> int:
        """The port that this server listens to, as an `int`."""
        return self._port

    def get_application(self) -> ServerApplication:
        """Gets the server application instance being served.

        Returns:
            ServerApplication: The server application instance.
        """
        return self._app

    def start(self):
        """Starts the server.

        Raises:
            HTTPServerStartException: If the server fails to start.
        """
        app_mode = ApplicationContext.instance().get_application_mode()
        in_dev_mode = app_mode == ApplicationMode.DEVELOPMENT

        thread_pool_size = self._config_of(
            ServerConfiguration.SERVER.THREAD_POOL_SIZE
        )
        gzip_compression_enabled = self._config_of(
            ServerConfiguration.SERVER.ENABLE_GZIP_COMPRESSION
        )
        reverse_proxy_enabled = self._config_of(
            ServerConfiguration.SERVER.REVERSE_PROXY_ENABLED
        )
        max_header_size = self._config_of(
            ServerConfiguration.SERVER.MAX_REQUEST_HEADER_SIZE
        )
        max_body_size = self._config_of(
            ServerConfiguration.SERVER.MAX_REQUEST_BODY_SIZE
        )

        # Global configuration
        cherrypy.config.update({
            "server.socket_host": self._address,
            "server.socket_port": self._port,
            "server.thread_pool": thread_pool_size,
            "server.max_request_header_size": max_header_size.in_bytes(),
            "server.max_request_body_size": max_body_size.in_bytes(),
            "tools.proxy.on": reverse_proxy_enabled,
            "tools.sessions.on": False,
            "tools.gzip.on": gzip_compression_enabled,
            "tools.log_headers.on": in_dev_mode,
            "engine.autoreload.on": in_dev_mode,
            "request.show_tracebacks": in_dev_mode,
            "request.show_mismatched_params": in_dev_mode,
            "checker.on": in_dev_mode,
        })

        # Application configuration
        config = {
            "/": {
                "error_page.default": self._app.on_request_error,
                "request.error_response": self._app.on_unhandled_error,
            }
        }

        LOG.log(f"Running on Python {platform.python_version()}")
        cherrypy.config.update(config)
        app_root_path = self._app.root_path()
        LOG.log(f"Mounting application endpoints to path '{app_root_path}'")
        cherrypy.request.hooks.attach(
            "before_finalize",
            self._app.on_request_processed
        )
        cherrypy.tree.mount(self._app, app_root_path, config)
        self._mount_static_directories(app_root_path)
        cherrypy.engine.subscribe("before_request", self._app.on_request_start)
        cherrypy.engine.subscribe("after_request", self._app.on_request_end)
        LOG.log("Starting HTTP engine")
        self._start_engine()
        LOG.log("HTTP engine started")

    def run(self):
        """Runs the server loop.

        The server must first be started.
        This is a blocking call.
        """
        LOG.log("Fathom HTTP server ready to accept requests")
        if self._event_ready is not None:
            self._event_ready.set()

        if self._event_shutdown is not None:
            self._start_shutdown_monitor_thread()

        cherrypy.engine.block()
        LOG.log("Stopping")

    def stop(self):
        """Stops the HTTP engine gracefully if possible."""
        if self._is_stop_triggered():
            return

        LOG.log("Stopping HTTP engine")
        cherrypy.engine.exit()

    def status_code(self) -> int:
        """Returns the status code of the server.

        Returns:
            int: The status code of the HTTP server.
        """
        return 0

    @staticmethod
    def get_assigned_server() -> "ServerHTTP":
        """Gets the server instance that was assigned to this application.

        Returns:
            ServerHTTP: The assigned server instance.
        
        raises:
            RuntimeError: If no server instance has been assigned.
        """
        if _SERVER_HTTP is None:
            raise RuntimeError("No server instance has been assigned yet")

        return _SERVER_HTTP

    def _config_of(self, key):
        return self._config.get_required_value(
            key,
            or_raise=HTTPServerStartException
        )

    def _mount_static_directories(self, app_root_path: str):
        for mount_path, directory in self._app.static_directories().items():
            if not directory.is_directory():
                raise HTTPServerStartException(
                    "Specified static directory "
                    f"is not a valid directory: '{directory}'"
                )

            self._mount_static_directory(mount_path, directory, app_root_path)

    def _mount_static_directory(self, mount_path, directory, app_root_path):
        mount_path = mount_path.strip()
        if not mount_path:
            raise HTTPServerStartException(
                "A static directory HTTP path cannot be empty"
            )

        try:
            parsed_path = URL(mount_path)
        except (InvalidURLException, ValueError) as error:
            raise HTTPServerStartException(
                f"Invalid static directory HTTP path: '{mount_path}'"
            ) from error

        if (
            parsed_path.scheme
            or not parsed_path.authority.is_empty()
            or parsed_path.query
            or parsed_path.fragment
        ):
            raise HTTPServerStartException(
                "A static directory HTTP path must be a URL path without "
                "a scheme, host, query string, or fragment"
            )

        path_parts = parsed_path.path.split("/")
        if any(part in (".", "..") for part in path_parts):
            raise HTTPServerStartException(
                "A static directory HTTP path must not contain traversal "
                "segments"
            )

        mount_path = "/" + "/".join(
            part for part in path_parts if part
        )

        if mount_path == app_root_path:
            raise HTTPServerStartException(
                "The static directory HTTP path conflicts with the "
                f"application endpoint path '{app_root_path}'"
            )

        config = {
            "/": {
                "tools.staticdir.on": True,
                "tools.staticdir.dir": str(directory.path),
                "tools.staticdir.index": "index.html",
                f"{STATIC_DIRECTORY_REDIRECT_CONFIG_PREFIX}.on": True,
                (
                    f"{STATIC_DIRECTORY_REDIRECT_CONFIG_PREFIX}.directory"
                ): str(directory.path),
                f"{STATIC_DIRECTORY_REDIRECT_CONFIG_PREFIX}.index": (
                    "index.html"
                ),
            }
        }
        LOG.log(f"Mounting directory '{directory}' to path '{mount_path}'")
        cherrypy.tree.mount(None, mount_path, config)

    def _start_shutdown_monitor_thread(self):
        thread_name = "ShutdownMonitor"
        shutdown_thread = threading.Thread(
            target=_monitor_shutdown_event,
            name=thread_name,
            args=(self, self._event_shutdown),
            daemon=True,
        )
        shutdown_thread.start()
        LOG.log(f"Started monitor thread '{thread_name}'")

    def _is_stop_triggered(self):
        engine = cherrypy.engine
        stopped_states = (
            None, engine.states.STOPPED, # type: ignore
            engine.states.STOPPING, engine.states.EXITING # type: ignore
        )
        state = getattr(engine, "state", None)
        if state in stopped_states:
            return True

        return False

    def _start_engine(self):
        try:
            if self._config[ServerConfiguration.SERVER.PORT_CHECK_BIND]:
                self._try_bind_socket()

            cherrypy.engine.start()
        except OSError as error:
            LOG.log("Error: Failed to start HTTP engine")
            if error.strerror:
                LOG.log(error.strerror)

            msg = str(error)
            exception = HTTPServerStartException
            if error.errno == errno.EACCES:
                msg = f"Insufficient permissions to bind to port {self._port}"
                LOG.log(msg)
                exception = CannotBindToPortException
            elif error.errno == errno.EADDRINUSE:
                msg = f"Port {self._port} is already in use by another process"
                LOG.log(msg)
                exception = CannotBindToPortException

            raise exception(
                f"Failed to start HTTP engine: {msg}"
            ) from error

    def _try_bind_socket(self):
        """Explicitly checks if we can bind to the port before starting
        the engine because CherryPy binds to the socket in a separate thread
        and we can't cleanly handle that if an error occurs.
        """
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        os = SystemEnvironment.instance().get_operating_system()
        if os == OperatingSystem.GNU_LINUX:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if os == OperatingSystem.MS_WINDOWS:
            # pylint: disable=no-member
            sock.setsockopt(
                socket.SOL_SOCKET,
                socket.SO_EXCLUSIVEADDRUSE, # type: ignore
                1
            )

        try:
            sock.bind((self._address, self._port))
        finally:
            sock.close()


def assign(server: ServerHTTP) -> ServerHTTP:
    """Assigns the given server instance as the server being used for this app.

    Args:
        server (ServerHTTP): The server instance to assign.

    Returns:
        ServerHTTP: The server instance that was assigned.
    """
    # pylint: disable=global-statement
    global _SERVER_HTTP
    _SERVER_HTTP = server
    return server

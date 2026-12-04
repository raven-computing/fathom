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
"""CLI command handling for the server serve command."""

from raven.fathom.base import ApplicationContext, ApplicationMode
from raven.fathom.server.cli.command import ServerCommand
from raven.fathom.server.core.logging import Logger
from raven.fathom.server.core.config import ConfigurationManager
from raven.fathom.server.core.config import ServerConfiguration
from raven.fathom.server.core.signal import CommandSignalHandler
from raven.fathom.server.net.http.server import assign
from raven.fathom.server.net.http.server import ServerHTTP
from raven.fathom.server.net.http.server import HTTPServerStartException
from raven.fathom.server.net.routes import FathomServer


LOG = Logger.get()


def _start(server: ServerHTTP):
    try:
        LOG.d("Starting HTTP server on port %d", server.port)
        server.start()
    except HTTPServerStartException:
        LOG.e("Failed to start Fathom server")
        raise


class ServeCommand(ServerCommand):
    """Implementation of the default command to server client requests.

    Starts and runs the HTTP server application until stopped.
    """

    def __init__(self, args):
        super().__init__(args)
        self.server = None

    def execute(self) -> int:
        with CommandSignalHandler(self):
            config = ConfigurationManager().get_server_config()
            server = ServerHTTP(
                FathomServer(config),
                config,
                self.args.ready_event,
                self.args.shutdown_event
            )
            port = config[ServerConfiguration.SERVER.PORT_LISTEN]
            LOG.i("Starting Fathom server on port %d", port)
            server = assign(server)
            self.server = server
            _start(server)
            app_mode = ApplicationContext.instance().get_application_mode()
            debug_mode = config[ServerConfiguration.SERVER.DEBUG_MODE_ENABLED]
            if app_mode == ApplicationMode.PRODUCTION and debug_mode:
                LOG.w(
                    "The debug mode of the server is enabled. "
                    "This is not suitable for a production environment."
                )

            LOG.d("Entering blocking server loop")
            server.run()
            LOG.d("Left blocking server loop")

            LOG.i("Fathom server has been stopped")
            status_code = server.status_code()
            LOG.d("HTTP server completed with status code %d", status_code)
            return status_code

    def cancel(self):
        if self.server is not None:
            LOG.d("Signaling stop command to server")
            self.server.stop()

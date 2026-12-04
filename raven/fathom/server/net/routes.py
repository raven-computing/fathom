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
"""Definition of the Fathom `ServerApplication` with its exposed routes."""

from raven.fathom.base import Configuration, File
from raven.fathom.server.domain import DeploymentSite
from raven.fathom.server.core.config import ServerConfiguration
from raven.fathom.server.net.defaults import SERVER_ROOT_PATH_V1
from raven.fathom.server.net.http.application import ServerApplication
from raven.fathom.server.controllers import InteractionController
from raven.fathom.server.controllers import PublicController
from raven.fathom.server.controllers import SignupController


class FathomServer(ServerApplication):
    """The Fathom server application."""

    def __init__(self, config: Configuration):
        super().__init__()
        self._config = config
        self.public = PublicController()
        self.user = SignupController()
        self.interact = InteractionController()

    def root_path(self) -> str:
        return SERVER_ROOT_PATH_V1

    def static_directories(self) -> dict[str, File]:
        enable_key = ServerConfiguration.SERVER.DEPLOYMENT_SITE_SERVING_ENABLED
        if not self._config.value_of(enable_key):
            return {}

        site = DeploymentSite(self._config)
        mount_path = self._config.get_required_value(
            ServerConfiguration.SERVER.DEPLOYMENT_SITE_PATH
        )
        return {mount_path: site.directory}

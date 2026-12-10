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
"""Fathom: Manage the Release of Documentation.

This is the public client API.

**Important:**  
Only symbols that can be imported by consumers through
the `raven.fathom.client` package are part of the API.  
DO NOT import symbols from specific modules directly. This is not supported
by the API contract and may break between versions.
"""

__all__ = [
    "ENVIRONMENT_VARIABLE_USER_NAME",
    "ENVIRONMENT_VARIABLE_USER_PASSWORD",
    "ClientAuthentication",
    "DeploymentResult",
    "FathomDeployment",
    "DeploymentException",
    "DocumentationResource",
    "DocsFile",
    "DocsDir",
    "ServerLocator",
    "FATHOM_CLIENT_LOGGER_NAME",
    "FathomClientException",
    "FileSize",
    "FileSizeUnit",
    "FileSizeRange",
    "UNBOUND_FILE_SIZE",
    "FileFilter",
    "Project",
    "Version",
]

from raven.fathom.base import Dependencies as _Dependencies

from .authentication import ENVIRONMENT_VARIABLE_USER_NAME
from .authentication import ENVIRONMENT_VARIABLE_USER_PASSWORD
from .authentication import ClientAuthentication
from .deployment import DeploymentResult
from .deployment import FathomDeployment
from .deployment import DeploymentException
from .documentation import DocumentationResource
from .documentation import DocsFile
from .documentation import DocsDir
from .locator import ServerLocator
from .logging import FATHOM_CLIENT_LOGGER_NAME
from .exceptions import FathomClientException
from .filter import FileSize
from .filter import FileSizeUnit
from .filter import FileSizeRange
from .filter import UNBOUND_FILE_SIZE
from .filter import FileFilter
from .project import Project
from .version import Version

from ._provider import ClientProvider as _ProviderImpl

_Dependencies.register(_ProviderImpl())

del _ProviderImpl
del _Dependencies

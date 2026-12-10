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
"""Implements a function to retrieve project details.

Defines the project type that is exposed in the public client API.
"""

from dataclasses import dataclass

from raven.fathom.base import Project as ProjectBase
from raven.fathom.base import ProjectVersion as ProjectVersionBase
from raven.fathom.base import Configuration
from raven.fathom.base.project import _validate_project_identifier
from raven.fathom.base.project import _validate_project_string
from raven.fathom.client.config import ProjectConfiguration


def _gather_from_project_configuration(config: Configuration) -> ProjectBase:
    project_id = config[ProjectConfiguration.PROJECT.IDENTIFIER]
    project = ProjectBase(project_id or "")
    project.name = config[ProjectConfiguration.PROJECT.NAME] or ""
    project.description = (
        config[ProjectConfiguration.PROJECT.DESCRIPTION] or ""
    )
    version = config[ProjectConfiguration.PROJECT.VERSION] or ""
    if version:
        project.version = ProjectVersionBase(version)

    project.domain = config[ProjectConfiguration.PROJECT.DOMAIN] or ""
    project.assets = config[ProjectConfiguration.PROJECT.ASSETS] or ""
    return project


def load_client_project(
    config: Configuration
) -> ProjectBase:
    """Retrieves the client project details.

    Args:
        config (Configuration): The project configuration. May be empty.

    Returns:
        Project: The loaded project details.

    Raises:
        MalformedConfigurationValueException: If the project configuration
            is malformed or missing required values.
    """
    project = _gather_from_project_configuration(config)
    return project


@dataclass
class Project:
    """Represents a project for which a Fathom deployment
    can be carried out.

    If a field is assigned a value that exceeds the maximum length of 256,
    or if `identifier` contains characters outside the supported set.

    Attributes:
        identifier (str): The project's unique identifier. May contain
            ASCII letters, digits, periods, underscores, and hyphens,
            up to a maximum length of 256 characters.
        name (str): The human-readable project name. Must not exceed
            256 characters. Defaults to an empty string.
        description (str): A human-readable summary of the project. Must not
            exceed 256 characters. Defaults to an empty string.
        version (str): The identifier of the project version to deploy. Must
            not exceed 256 characters. Defaults to an empty string.
    """

    identifier: str

    name: str = ""

    description: str = ""

    version: str = ""

    def __setattr__(self, name, value):
        if name == "identifier":
            _validate_project_identifier(value)
        elif name in ("name", "description", "version"):
            _validate_project_string(name, value)

        object.__setattr__(self, name, value)

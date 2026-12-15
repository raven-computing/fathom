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
"""Implements a function to retrieve client authentication details."""

from typing import TYPE_CHECKING, Final, Optional, TypeAlias

from raven.fathom.base import ClientAuthentication as ClientAuthenticationBase
from raven.fathom.base import SystemEnvironment, InputPrompt
from raven.fathom.base import Configuration
from raven.fathom.base.context import APPLICATION_PROJECT_ID
from raven.fathom.client.config import UserConfiguration, ProjectConfiguration
from raven.fathom.client.logging import Logger

if TYPE_CHECKING:
    from raven.fathom.client.cli.arguments import AppArgs


LOG = Logger.get()

ENVIRONMENT_VARIABLE_USER_NAME: Final[str] = (
    f"{APPLICATION_PROJECT_ID.upper()}_CLIENT_USERNAME"
)
"""The name of the environment variable to set when the client username should
be specified through the system environment.
"""

ENVIRONMENT_VARIABLE_USER_PASSWORD: Final[str] = (
    f"{APPLICATION_PROJECT_ID.upper()}_CLIENT_PASSWORD"
)
"""The name of the environment variable to set when the client password should
be specified through the system environment.
"""


ClientAuthentication: TypeAlias = ClientAuthenticationBase


def _set_client_authentication(auth, username, password):
    if username:
        auth.username = username

    if password:
        auth.password = password


def _has_server_entry(project_config: Configuration) -> bool:
    return (
        not project_config.is_empty()
        and project_config.has_section(ProjectConfiguration.SERVER)
    )


def _gather_from_user_configuration(
    auth: ClientAuthentication,
    server_name: str,
    user_config: Configuration
):
    available_servers = user_config.get_repeatable_sections(
        UserConfiguration.SERVER
    )
    for server in available_servers:
        if server.value_of(UserConfiguration.SERVER.NAME) == server_name:
            username = auth.username
            password = auth.password
            if not username:
                username = server.value_of(
                    UserConfiguration.SERVER.USERNAME
                )

            if not password:
                password = server.value_of(
                    UserConfiguration.SERVER.PASSWORD
                )

            _set_client_authentication(auth, username, password)
            break
    else:
        LOG.w(
            "Authentication references server '%s' but no such "
            "server could be found in the user configuration",
            server_name,
        )
        LOG.w("You might have an outdated or wrong configuration setup")


def _find_password_for_username(
    user_config: Configuration,
    username: str,
    server_name: Optional[str] = None,
) -> str:
    """Finds the password associated with a username in user configuration."""
    available_servers = user_config.get_repeatable_sections(
        UserConfiguration.SERVER
    )
    if server_name:
        for server in available_servers:
            if (
                server.value_of(UserConfiguration.SERVER.NAME) == server_name
                and server.value_of(
                    UserConfiguration.SERVER.USERNAME
                ) == username
            ):
                password = server.value_of(
                    UserConfiguration.SERVER.PASSWORD
                )
                if password:
                    return password

    for server in available_servers:
        if server.value_of(UserConfiguration.SERVER.USERNAME) == username:
            password = server.value_of(
                UserConfiguration.SERVER.PASSWORD
            )
            if password:
                return password

    return ""


def _gather_from_configuration(
    auth: ClientAuthentication,
    user_config: Configuration,
    project_config: Configuration,
    server_name: Optional[str] = None,
):
    username = ""
    password = ""
    if _has_server_entry(project_config):
        username = project_config.value_of(
            ProjectConfiguration.SERVER.USERNAME
        )
        password = project_config.value_of(
            ProjectConfiguration.SERVER.PASSWORD
        )
        _set_client_authentication(auth, username, password)
        if not username or not password:
            server_name = (
                server_name
                or project_config.value_of(ProjectConfiguration.SERVER.NAME)
            )
            if server_name:
                _gather_from_user_configuration(auth, server_name, user_config)
    elif server_name is not None:
        _gather_from_user_configuration(auth, server_name, user_config)


def _gather_from_environment(
    auth: ClientAuthentication,
    environment: SystemEnvironment
):
    username = environment.get_variable(ENVIRONMENT_VARIABLE_USER_NAME)
    password = environment.get_variable(ENVIRONMENT_VARIABLE_USER_PASSWORD)
    _set_client_authentication(auth, username, password)


def _gather_from_cli_arguments(
    auth: ClientAuthentication,
    args: "AppArgs",
    user_config: Configuration,
    project_config: Configuration,
    server_name: Optional[str],
    environment_password: str,
):
    if args.password:
        auth.password = args.password

    if args.user:
        lower_username = auth.username
        lower_password = auth.password
        auth.username = args.user

        if not args.password:
            password = _find_password_for_username(
                user_config,
                args.user,
                server_name,
            )
            if password:
                auth.password = password
            else:
                auth.password = ""

                if environment_password:
                    auth.password = environment_password
                elif _has_server_entry(project_config):
                    project_password = project_config.value_of(
                        ProjectConfiguration.SERVER.PASSWORD
                    )
                    if project_password:
                        auth.password = project_password
                    elif lower_password and lower_username == args.user:
                        auth.password = lower_password


def _validate_username(entered_input: str) -> bool:
    if entered_input:
        return True

    LOG.i("Please specify the username")
    return False


def _validate_password(entered_input: str) -> bool:
    if entered_input:
        return True

    LOG.i("Please specify the password")
    return False


def _gather_from_user_prompt(auth: ClientAuthentication, sys_in: InputPrompt):
    if not auth.username or not auth.password:
        LOG.i("Authentication is required to perform this action")
        if not auth.username:
            auth.username = sys_in.read(
                "User: ",
                validator=_validate_username
            )

        if not auth.password:
            auth.password = sys_in.read(
                f"Password for user {auth.username}: ",
                secret=True,
                validator=_validate_password
            )


def load_client_authentication(
    args: "AppArgs",
    user_config: Configuration,
    project_config: Configuration,
    server_name: Optional[str] = None,
) -> ClientAuthentication:
    """Retrieves the client authentication details.

    The searched client authentication details consist of username
    and password. This data is searched for in the following order, where
    successive individual findings may override previous ones:

    1. Configuration files
    2. Environment variables
    3. Command line arguments
    4. User input prompt

    If no username or password is found using the first three options, the
    user will be prompted interactively to enter the missing data.

    In the first step, the project configuration file, if not empty,
    is searched for authentication details. The project configuration may
    refer to a specific server in its server section, in which case the
    corresponding server information is looked up in the user configuration.

    A username specified through the command line takes precedence over
    lower-priority usernames. If no command-line password is specified, the
    corresponding password is looked up for that username in the user
    configuration before lower-priority password sources are considered.

    Args:
        args (AppArgs): The command line arguments. May be empty.
        user_config (Configuration): The user configuration. May be empty.
        project_config (Configuration): The project configuration.
            May be empty.
        server_name (str): The name of the selected server.
            If provided, it is used to resolve user credentials from the
            matching configuration entry.

    Returns:
        ClientAuthentication: The loaded client authentication details.
    """
    authentication = ClientAuthentication()
    _gather_from_configuration(
        authentication,
        user_config,
        project_config,
        server_name,
    )
    environment = SystemEnvironment.instance()
    environment_password = environment.get_variable(
        ENVIRONMENT_VARIABLE_USER_PASSWORD
    ) or ""
    _gather_from_environment(authentication, environment)
    _gather_from_cli_arguments(
        authentication,
        args,
        user_config,
        project_config,
        server_name,
        environment_password,
    )
    _gather_from_user_prompt(authentication, InputPrompt.instance())
    return authentication

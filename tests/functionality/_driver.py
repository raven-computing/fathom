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
"""Functionality testing facilities.

Provides driver classes that allow functionality tests to programmatically
start and interact with the Fathom client and server applications.

The `ClientDriver` executes the Fathom CLI client in-process and captures
its stdout/stderr output. The `ServerDriver` launches the Fathom server in
a separate process and manages its lifecycle.
"""

import sys
import io
import multiprocessing

from multiprocessing.synchronize import Event
from contextlib import ExitStack, nullcontext, redirect_stdout, redirect_stderr
from typing import Optional, Final, Type, NoReturn
from unittest.mock import patch

from raven.fathom.base import ApplicationContext, ApplicationMode
from raven.fathom.base import File
from raven.fathom.base import Configuration, ConfigurationLoader
from raven.fathom.base import ConfigurationDefinition
from raven.fathom.base import OperatingSystem
from raven.fathom.client.config import UserConfiguration
from raven.fathom.client.cli import main as client_main
from raven.fathom.client.cli import ExitStatus as ClientExitStatus
from raven.fathom.server.cli import main as server_main
from raven.fathom.server.cli import ExitStatus as ServerExitStatus
from raven.fathom.server.core.config import ConfigurationManager
from raven.fathom.server.datastore import DatabaseManager
from raven.fathom.server.dao.api import DataAccess
from raven.fathom.server.net.defaults import SERVER_ROOT_PATH_V1

from tests.fixtures import DEFAULT_SERVER_PORT_TESTING
from tests.functionality._env import ClientEnvironment, ServerEnvironment


_TEST_RES_DIR = File(__file__).get_parent_directory() / "fixtures/res"

# Default timeout in seconds when waiting for the server to become ready.
_SERVER_READY_TIMEOUT: Final = 15.0

# Timeout in seconds for a graceful server shutdown before force-killing.
_SERVER_SHUTDOWN_TIMEOUT: Final = 5.0


def _create_stdin_context(lines):
    if lines is None:
        return nullcontext()

    if not lines:
        return io.StringIO("")

    stdin_buffer = io.StringIO("\n".join(lines) + "\n")
    return patch.object(sys, "stdin", stdin_buffer)


def _convert_client_sys_exit(sys_exit: SystemExit) -> ClientExitStatus:
    if isinstance(sys_exit.code, int):
        try:
            return ClientExitStatus(sys_exit.code)
        except ValueError:
            raise ValueError(
                f"Numeric client exit status code {sys_exit.code} "
                "is not a valid ExitStatus type"
            ) from None

    if sys_exit.code is None:
        return ClientExitStatus.SUCCESS

    return ClientExitStatus.UNKNOWN_ERROR


def _convert_server_sys_exit(
    sys_exit: SystemExit | int | None
) -> ServerExitStatus | None:
    if isinstance(sys_exit, SystemExit):
        if isinstance(sys_exit.code, int):
            sys_exit = sys_exit.code
        elif sys_exit.code is None:
            return ServerExitStatus.SUCCESS

    if isinstance(sys_exit, int):
        try:
            return ServerExitStatus(sys_exit)
        except ValueError:
            raise ValueError(
                f"Numeric server exit status code {sys_exit} "
                "is not a valid ExitStatus type"
            ) from None

    return None


def _invoke_server_main(argv: list[str]) -> NoReturn:
    """Invokes the `main()` function of the server but sets the
    exit status code via `sys.exit()` instead of returning it.
    """
    sys.exit(server_main(argv))


class ServerStartupException(Exception):
    """Raised when the Fathom server fails to start within the expected
    time or the server process terminates prematurely.
    """


class ClientDriver:
    """Driver for the Fathom client in functionality tests.

    Executes the Fathom client in-process (same Python interpreter of
    the caller) and captures its stdout and stderr output. This allows tests
    to both inspect the exit status and assert on the textual output produced
    by the client.

    A fresh `ClientDriver` should be created for each test method to
    ensure isolation. The `TestCase` base class handles this automatically.
    """

    def __init__(self, env: ClientEnvironment):
        self._env = env
        self._exit_status: Optional[ClientExitStatus] = None
        self._stdin: Optional[list[str]] = None
        self._stdout: str = ""
        self._stderr: str = ""
        self._has_executed: bool = False

    @property
    def env(self) -> ClientEnvironment:
        """The `SystemEnvironment` implementation used by the Fathom client
        during functionality tests.
        """
        return self._env

    @property
    def exit_status(self) -> Optional[ClientExitStatus]:
        """The exit status of the last client execution.

        Is `None` if `execute()` has not been called yet.
        """
        return self._exit_status

    @property
    def stdin(self) -> Optional[list[str]]:
        """The predefined stdin lines for client execution.

        Each item is exposed to the client as one newline-terminated line.
        If `None`, the client reads from the underlying process stdin.
        """
        if self._stdin is None:
            return None

        return list(self._stdin)

    @stdin.setter
    def stdin(self, lines: Optional[list[str]]):
        self._stdin = None if lines is None else list(lines)

    @property
    def stdout(self) -> str:
        """The captured stdout output of the last client execution.

        Is an empty string if `execute()` has not been called yet.
        """
        return self._stdout

    @property
    def stderr(self) -> str:
        """The captured stderr output of the last client execution.

        Is an empty string if `execute()` has not been called yet.
        """
        return self._stderr

    def execute(self, *args: str):
        """Executes the Fathom CLI client with the given arguments.

        The client runs in-process. Its stdout and stderr are captured and
        made available via the `stdout` and `stderr` properties. The exit
        status is available via `exit_status`.

        Args:
            args: The CLI arguments to pass to the client, e.g. ``"deploy"``.
                The program name (``"fathom"``) is prepended automatically.
        """
        exec_args = ["fathom"] + list(args)
        stdout_buffer = io.StringIO()
        stderr_buffer = io.StringIO()
        stdin_context = _create_stdin_context(self._stdin)
        with ExitStack() as stack:
            stack.enter_context(stdin_context)
            stack.enter_context(redirect_stdout(stdout_buffer))
            stack.enter_context(redirect_stderr(stderr_buffer))
            try:
                self._exit_status = client_main(exec_args)
            except SystemExit as sys_exit:
                self._exit_status = _convert_client_sys_exit(sys_exit)

        self._stdout = stdout_buffer.getvalue()
        self._stderr = stderr_buffer.getvalue()
        self._has_executed = True

    def has_executed(self) -> bool:
        """Checks whether the client has been executed at least once.

        Returns:
            bool: `True` if `execute()` has been called.
        """
        return self._has_executed

    def get_user_configuration_file(self) -> File:
        """Gets the file that is used to store the user configuration.

        Returns:
            File: The file where the user configuration is stored
                for the client under test.
        """
        user_home = self.env.get_home_path()
        assert user_home is not None
        return File(user_home / ".config/fathom/user.cfg")

    def get_project_configuration_file(self) -> File:
        """Gets the file that is used to store the project configuration.

        Returns:
            File: The file where the project configuration is stored
                for the client under test.
        """
        cwd = self.env.get_current_working_directory()
        return File(cwd / "fathom.cfg")

    def load_configuration(
        self,
        definition: Type[ConfigurationDefinition],
        file: File
    ) -> Configuration:
        """Loads the configuration from the specified config file.

        Args:
            definition (Type[ConfigurationDefinition]): The configuration
                definition class to use for loading and validation.
            file (File): The configuration file to load the configuration from.

        Returns:
            Configuration: The loaded configuration from the specified file.
        """
        return ConfigurationLoader(
            definition,
            enable_validation=True
        ).load(file)

    def save_configuration(self, config: Configuration, target: File):
        """Saves the given `Configuration` object to the specified config file.

        The parent directory is created automatically if it
        does not already exist.

        Args:
            config (Configuration): The user config to store in the filesystem.
            target (File): The file where to store the given configuration.
        """
        target.get_parent_directory().create_directory_tree()
        ConfigurationLoader().store(config, target)

    def save_user_configuration(self, config: Configuration):
        """Saves the given `Configuration` object to the user config file.

        Args:
            config (Configuration): The user config to store in the filesystem.
        """
        self.save_configuration(config, self.get_user_configuration_file())

    def save_project_configuration(self, config: Configuration):
        """Saves the given `Configuration` object to the project config file.

        Args:
            config (Configuration): The project config to store
                in the filesystem.
        """
        self.save_configuration(config, self.get_project_configuration_file())

    def set_up_configuration_files(
        self,
        user_config: Configuration,
        project_config: Configuration
    ):
        """Sets up and saves client-related configuration files
        (user and project configs) in the filesystem.

        Overwrites the configuration files if they already exist.

        Args:
            user_config (Configuration): The user configuration to use.
            project_config (Configuration): The project configuration to use.
        """
        self.save_user_configuration(user_config)
        self.save_project_configuration(project_config)

    def set_authentication_in(
        self,
        config: Configuration,
        username: Optional[str],
        password: Optional[str]
    ):
        """Sets the specified client authentication credentials in all server
        sections of the specified user configuration.

        The new credentials are only set in the specified `Configuration`
        object. Call `save_user_configuration()` to persist the changed
        configuration in the filesystem.

        By specifying only either `username` or `password` as a non-empty
        string and leaving the other argument `None` you can only set one
        of the two.

        Args:
            config (Configuration): The user configuration where to apply
                the new authentication credentials.
            username (str): The username to set.
                May be `None` to not set a username.
            password (str): The password to set.
                May be `None` to not set a password.
        """
        for server_config in config.get_repeatable_sections(
            UserConfiguration.SERVER
        ):
            if username is not None:
                server_config[UserConfiguration.SERVER.USERNAME] = username

            if password is not None:
                server_config[UserConfiguration.SERVER.PASSWORD] = password


class ServerDriver:
    """Driver for the Fathom server in functionality tests.

    Launches the Fathom server in a child process and manages its
    lifecycle. The server is started via `execute()` and stopped via
    `shutdown()`. The `TestCase` base class takes care of starting a
    fresh server before each test method and shutting it down after
    that method completes.
    The test server uses a separate port to avoid conflicts with other running
    server instances so that tests can run in parallel to a running
    development server.
    """

    def __init__(self, env: ServerEnvironment):
        self._env = env
        self._stdin: Optional[list[str]] = None
        self._stdout: str = ""
        self._stderr: str = ""
        self._exit_status: Optional[ServerExitStatus] = None
        self._command_exit_status: Optional[ServerExitStatus] = None
        self._proc: Optional[multiprocessing.Process] = None
        self._event_server_shutdown: Optional[Event] = None

    @property
    def env(self) -> ServerEnvironment:
        """The `SystemEnvironment` implementation used by the Fathom server
        during functionality tests.
        """
        return self._env

    @property
    def exit_status(self) -> Optional[ServerExitStatus]:
        """The exit status of the Fathom server process.

        This is the exit status of the server process itself, not of any
        server CLI commands executed via `execute()`. It is set after the
        server process terminates.

        Is `None` if the server has not yet terminated.
        """
        return self._exit_status

    @property
    def command_exit_status(self) -> Optional[ServerExitStatus]:
        """The exit status of the last run Fathom server CLI command.

        Is `None` if no server CLI command has been executed yet.
        """
        return self._command_exit_status

    @property
    def stdin(self) -> Optional[list[str]]:
        """The predefined stdin lines for server CLI execution.

        Each item is exposed to the command as one newline-terminated line.
        If `None`, the server reads from the underlying process stdin.
        """
        if self._stdin is None:
            return None

        return list(self._stdin)

    @stdin.setter
    def stdin(self, lines: Optional[list[str]]):
        self._stdin = None if lines is None else list(lines)

    @property
    def stdout(self) -> str:
        """The captured stdout output of the last server command execution.

        This is the captured stdout output of the last server
        command executed via `execute()`.

        Is an empty string if `execute()` has not been called yet.
        """
        return self._stdout

    @property
    def stderr(self) -> str:
        """The captured stderr output of the last server command execution.

        This is the captured stderr output of the last server
        command executed via `execute()`.

        Is an empty string if `execute()` has not been called yet.
        """
        return self._stderr

    @property
    def datastore(self) -> DataAccess:
        """The data access object of the Fathom server.

        Returns:
            DataAccess: The data access object.
        """
        with ApplicationContext.create_instance().initialize(
            ApplicationMode.TESTING, File(self._env.cwd)
        ):
            db_manager = DatabaseManager()
            db_manager.locate_application_database()
            db = db_manager.get_database()
            if not db.is_connected():
                db.connect()

            return DataAccess.instance()

    def is_running(self) -> bool:
        """Checks whether the server process is currently running.

        Returns:
            bool: `True` if the server process is alive.
        """
        return self._proc is not None and self._proc.is_alive()

    def get_root_path(self) -> str:
        """Returns the root path of the Fathom server application.

        Returns:
            str: The base path component under which the server application
                is being served. Has a leading '/' character.
        """
        return SERVER_ROOT_PATH_V1

    def get_default_port(self) -> int:
        """Returns the network port used by the Fathom server when testing.

        Returns:
            int: The default server port used by the test server.
        """
        return DEFAULT_SERVER_PORT_TESTING

    def initialize_datastore(
        self,
        sql_file: Optional[str] = None,
        create_schema: bool = True
    ):
        """Initializes the server datastore before the server process starts.

        Creates the database schema and, optionally, pre-populates it with
        data from a SQL file. Must be called before `execute()` so that the
        server finds an existing database on startup and skips its own
        built-in seeding.

        Args:
            sql_file (str): Path to a ``.sql`` file containing arbitrary SQL
                statements to load into the database. If ``None``, the schema
                is created but left empty.
            create_schema (bool): A boolean flag indicating whether to inspect
                the available backend data models in their current state and
                automatically create the schema inside the datastore before
                the SQL of the specified file is run against the datastore.
        """
        if self.is_running():
            raise RuntimeError(
                "Cannot initialize the datastore while the server is running. "
                "You must call initialize_datastore() before `execute()`."
            )

        with ApplicationContext.create_instance().initialize(
            ApplicationMode.TESTING, File(self._env.cwd)
        ):
            db_manager = DatabaseManager()
            db_manager.locate_application_database()
            db = db_manager.get_database()
            db.connect()
            if create_schema:
                db_manager.initialize_empty_database()

            if sql_file is not None:
                file = File(sql_file)
                if not file.path.is_absolute():
                    file = _TEST_RES_DIR / file

                sql = file.read_all_text()
                db.run_command(sql)

            db.disconnect()

    def disconnect_datastore(self):
        """Releases resources and shuts down the datastore."""
        db_manager = DatabaseManager()
        db_manager.shutdown()

    def execute(self, *args: str):
        """Executes a Fathom server CLI command with the given arguments.

        The server command runs in-process. Its stdout and stderr are captured
        and made available via the `stdout` and `stderr` properties. The exit
        status is available via `command_exit_status`.

        Args:
            args: The CLI arguments to pass to the server.
        """
        work_dir = str(self._env.get_current_working_directory())
        exec_args = [
            "fathom-server",
            "--working-directory",
            work_dir,
             "--port",
             str(self.get_default_port()),
        ] + list(args)

        stdout_buffer = io.StringIO()
        stderr_buffer = io.StringIO()
        stdin_context = _create_stdin_context(self._stdin)
        with ExitStack() as stack:
            stack.enter_context(stdin_context)
            stack.enter_context(redirect_stdout(stdout_buffer))
            stack.enter_context(redirect_stderr(stderr_buffer))
            try:
                self._command_exit_status = server_main(exec_args)
            except SystemExit as sys_exit:
                self._command_exit_status = _convert_server_sys_exit(sys_exit)

        self._stdout = stdout_buffer.getvalue()
        self._stderr = stderr_buffer.getvalue()

    def start(self, args: Optional[list[str]] = None):
        """Starts the Fathom server in a child process.

        Blocks until the server signals that it is ready to accept
        requests, or until the startup timeout expires.

        Args:
            args: The CLI arguments to pass to the server.
                The program name (``"fathom-server"``) is prepended
                automatically. Defaults to an empty argument list.

        Raises:
            ServerStartupException: If the server does not become ready
                within the timeout or the server process dies during
                startup.
        """
        if self.is_running():
            raise ServerStartupException(
                "Server is already running"
            )

        event_server_ready = multiprocessing.Event()
        events = [event_server_ready] # Must be the last arg
        if self._env.get_operating_system() == OperatingSystem.MS_WINDOWS:
            self._event_server_shutdown = multiprocessing.Event()
            events.insert(0, self._event_server_shutdown)

        if args is None:
            args = []

        exec_args = [
            "fathom-server", "--port", str(self.get_default_port())
        ] + args + events
        self._proc = multiprocessing.Process(
            target=_invoke_server_main,
            name="Fathom-Server-1",
            args=(exec_args,),
            daemon=True,
        )
        self._proc.start()
        is_ready = event_server_ready.wait(timeout=_SERVER_READY_TIMEOUT)
        if not is_ready:
            alive = self._proc.is_alive()
            self._force_shutdown()
            if not alive:
                hint = ""
                if self._exit_status == ServerExitStatus.CANNOT_BIND_TO_PORT:
                    hint = (
                        ". Another server instance bound to the same port "
                        "might be already running"
                    )
                raise ServerStartupException(
                    "Server process terminated prematurely during startup "
                    f"({self._exit_status!r}){hint}"
                )

            raise ServerStartupException(
                f"Server did not become ready within "
                f"{_SERVER_READY_TIMEOUT} seconds"
            )

        if not self._proc.is_alive():
            self._exit_status = _convert_server_sys_exit(self._proc.exitcode)
            raise ServerStartupException(
                "Server process terminated immediately after signalling "
                f"ready ({self._exit_status!r})"
            )

    def shutdown(self):
        """Shuts down the server process gracefully.

        Sends a SIGTERM to the server process and waits up to
        `_SERVER_SHUTDOWN_TIMEOUT` seconds for it to exit. If the process
        does not terminate within that time, it is forcefully killed.

        After shutdown, `exit_status` reflects the process exit code.
        """
        if self._proc is None:
            return

        if self._proc.is_alive():
            self._send_terminate_signal()
            self._proc.join(timeout=_SERVER_SHUTDOWN_TIMEOUT)
            if self._proc.is_alive():
                self._force_shutdown()

        if self._proc is not None:
            self._exit_status = _convert_server_sys_exit(self._proc.exitcode)
            self._proc = None

    def restart(self, args: Optional[list[str]] = None):
        """Restarts the server process.

        Shuts down the currently running server (if any) and starts
        a new one with the given arguments.

        Args:
            args: The CLI arguments to pass to the server. Defaults to
                an empty argument list.

        Raises:
            ServerStartupException: If the server does not become ready
                within the timeout.
        """
        self.shutdown()
        self.start(args or [])

    def save_server_configuration(self, config: Configuration):
        """Saves the given `Configuration` object to the server config file.

        If the server is already running, remember to restart it by
        calling `restart()` so that the new configuration values are loaded.

        Args:
            config (Configuration): The server config to store
                in the filesystem.
        """
        config_file = ConfigurationManager().get_default_config_file()
        ConfigurationLoader().store(
            config,
            File(self.env.get_current_working_directory()) / config_file
        )

    def set_up_configuration_files(self):
        """Sets up and saves server-related configuration files
        (main server config) in the filesystem.

        Overwrites the configuration files if they already exist.

        Args:
            server_config (Configuration): The Fathom server configuration
                to use.
        """
        self.save_server_configuration(
            ConfigurationManager().create_default_server_config()
        )

    def get_configuration(self) -> Configuration:
        """Loads the server configuration from its corresponding config file.

        The config file must exist on disk.
        Use `set_up_configuration_files()` to automatically generate a
        server config file with default values.

        Returns:
            Configuration: The server configuration read from the config file.
        """
        config_file = ConfigurationManager().get_default_config_file()
        return ConfigurationLoader().load(
            File(self.env.get_current_working_directory()) / config_file
        )

    def _send_terminate_signal(self):
        if self._env.get_operating_system() == OperatingSystem.MS_WINDOWS:
            assert self._event_server_shutdown is not None
            self._event_server_shutdown.set()
        else:
            assert self._proc is not None
            self._proc.terminate()

    def _force_shutdown(self):
        """Forcefully terminates the server process without waiting."""
        if self._proc is not None:
            try:
                self._proc.kill()
            except OSError:
                pass
            self._proc.join(timeout=2.0)
            self._exit_status = _convert_server_sys_exit(self._proc.exitcode)
            self._proc = None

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
"""Fathom server main entry point."""

import sys

from raven.fathom.base import ApplicationContext
from raven.fathom.base import File
from raven.fathom.base import log_stderr
from raven.fathom.server.core.logging import setup_server_logging
from raven.fathom.server.core.logging import shutdown_loggers
from raven.fathom.server.core.context import determine_server_application_mode
from raven.fathom.server.core.context import determine_server_working_directory
from raven.fathom.server.cli.arguments import AppArgs, parse_args
from raven.fathom.server.cli.arguments import AppCommand
from raven.fathom.server.cli.utils import show_version
from raven.fathom.server.cli.status import ExitStatus
from raven.fathom.server.cli.registry import create_command
from raven.fathom.server.core.config import ConfigurationManager
from raven.fathom.server.core.run import run_server_command


def _check_version_option(args) -> ExitStatus | None:
    if args.version:
        ok = show_version(args.version_short)
        return ExitStatus.SUCCESS if ok else ExitStatus.INTERNAL_ERROR

    return None


def _check_server_option(args: AppArgs) -> ExitStatus | None:
    if args.command != AppCommand.CHECK:
        return None

    ConfigurationManager().load_configs(args)
    command = create_command(args)
    return ExitStatus(command.execute())


def _check_config_file_option(args: AppArgs) -> ExitStatus | None:
    if args.config_file:
        config_file = File(args.config_file)
        if not config_file.path.is_absolute():
            log_stderr("Error: The configuration file path must be absolute.")
            return ExitStatus.FAILURE

        if not config_file.is_regular_file():
            log_stderr(
                f"Error: The configuration file '{config_file.path}' "
                "does not exist or is not a regular file."
            )
            return ExitStatus.FAILURE

    return None


def main(argv: list[str] | None = None) -> ExitStatus:
    """Main function of the Fathom server application.

    Args:
        argv (list): The list of str program arguments. Defaults to `sys.argv`.

    Returns:
        ExitStatus: The exit status of the program.
    """
    args = parse_args(sys.argv if argv is None else argv)

    if (status := _check_config_file_option(args)) is not None:
        return status

    work_dir = None
    if args.working_directory:
        work_dir = File(args.working_directory)
        if not work_dir.path.is_absolute():
            log_stderr(
                "Error: The working directory must be an absolute path."
            )
            return ExitStatus.FAILURE

        if not work_dir.is_directory():
            log_stderr(
                f"Error: The working directory '{work_dir.path}' "
                "does not exist or is not a directory."
            )
            return ExitStatus.FAILURE

    app_mode = determine_server_application_mode()
    if work_dir is None:
        work_dir = determine_server_working_directory(app_mode)

    app_ctx = ApplicationContext.create_instance()
    with app_ctx.initialize(app_mode, work_dir):
        try:
            if (status := _check_version_option(args)) is not None:
                return status

            if (status := _check_server_option(args)) is not None:
                return status

            setup_server_logging(args)
            return run_server_command(args)
        except Exception as ex:  # pylint: disable=broad-exception-caught
            log_stderr(f"Error: {ex}")
            return ExitStatus.INTERNAL_ERROR
        finally:
            shutdown_loggers()


if __name__ == "__main__":
    sys.exit(main(sys.argv))

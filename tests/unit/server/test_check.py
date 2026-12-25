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
"""Unit tests for the local server check command."""

import json
import contextlib

from io import StringIO
from unittest.mock import patch

from raven.fathom.base import Configuration
from raven.fathom.base import ConfigurationSection
from raven.fathom.base import ConnectionException
from raven.fathom.base import MethodHTTP
from raven.fathom.base import ResponseHTTP
from raven.fathom.base import StatusHTTP
from raven.fathom.base.testing import ConnectionHTTPMock
from raven.fathom.server.cli.arguments import AppArgs
from raven.fathom.server.cli.check import CheckCommand
from raven.fathom.server.cli.status import ExitStatus
from raven.fathom.server.core.config import ConfigurationManager
from raven.fathom.server.core.config import ServerConfiguration
from raven.fathom.server.core.version import Version

from tests.unit import TestCase


class TestCheckCommand(TestCase):
    """Unit tests for the `CheckCommand` class."""

    def setUp(self):
        super().setUp()
        self.version = Version(1, 2, 3, "beta4")
        self.config = Configuration()
        self.config.add_section(
            ConfigurationSection(ServerConfiguration.SERVER)
        )
        self.config[ServerConfiguration.SERVER.PORT_LISTEN] = 8081
        self.connection = ConnectionHTTPMock.instance()
        self.stdout = StringIO()
        self.stderr = StringIO()

    def _json_response(self, status: StatusHTTP, data: dict):
        return ResponseHTTP(
            status,
            {"Content-Type": "application/json"},
            json.dumps(data).encode("UTF-8"),
        )

    def _execute(self):
        command = CheckCommand(AppArgs())
        with contextlib.ExitStack() as stack:
            stack.enter_context(
                    patch.object(
                    Version,
                    "current",
                    return_value=self.version,
                )
            )
            stack.enter_context(
                patch.object(
                    ConfigurationManager,
                    "get_server_config",
                    return_value=self.config,
                )
            )
            stack.enter_context(patch("sys.stdout", self.stdout))
            stack.enter_context(patch("sys.stderr", self.stderr))
            status = command.execute()

        return status

    def test_execute_checks_local_server_version(self):
        self.connection.default_response = self._json_response(
            StatusHTTP.OK,
            {
                "status": "OK",
                "serverVersion": {
                    "identifier": str(self.version),
                },
            },
        )

        status = self._execute()

        self.assertEqual(status, ExitStatus.SUCCESS)
        self.assertEqual(len(self.connection.sent_requests), 1)
        request = self.connection.sent_requests[0]
        self.assertEqual(request.method, MethodHTTP.GET)
        self.assertEqual(
            str(request.url),
            "http://localhost:8081/api/v1/public/server-version",
        )
        self.assertEqual(request.timeout, 2_000)
        self.assertFalse(request.follow_redirects)
        self.assertFalse(request.use_proxy)
        self.assertEqual(self.stdout.getvalue(), "OK\n")
        self.assertEqual(self.stderr.getvalue(), "")

    def test_execute_warns_when_bound_to_non_loopback_address(self):
        self.config[ServerConfiguration.SERVER.ADDRESS_LISTEN] = "192.168.1.100"

        status = self._execute()

        self.assertEqual(status, ExitStatus.NOT_LISTENING_ON_LOOPBACK)
        self.assertIn("192.168.1.100", self.stderr.getvalue())
        self.assertEqual(len(self.connection.sent_requests), 0)
        self.assertEqual(self.stdout.getvalue(), "")

    def test_execute_does_not_warn_for_wildcard_address(self):
        for wildcard in ("0.0.0.0", "*", "::", "[::]"):
            with self.subTest(address=wildcard):
                self.stdout = StringIO()
                self.stderr = StringIO()
                self.config[ServerConfiguration.SERVER.ADDRESS_LISTEN] = (
                    wildcard
                )
                self.connection.default_response = self._json_response(
                    StatusHTTP.OK,
                    {
                        "status": "OK",
                        "serverVersion": {
                            "identifier": str(self.version),
                        },
                    },
                )

                status = self._execute()

                self.assertEqual(status, ExitStatus.SUCCESS)
                self.assertEqual(self.stderr.getvalue(), "")
                self.assertEqual(self.stdout.getvalue(), "OK\n")

    def test_execute_does_not_warn_for_loopback_address(self):
        for loopback in ("127.0.0.1", "::1", "[::1]", "localhost"):
            with self.subTest(address=loopback):
                self.stdout = StringIO()
                self.stderr = StringIO()
                self.config[ServerConfiguration.SERVER.ADDRESS_LISTEN] = (
                    loopback
                )
                self.connection.default_response = self._json_response(
                    StatusHTTP.OK,
                    {
                        "status": "OK",
                        "serverVersion": {
                            "identifier": str(self.version),
                        },
                    },
                )

                status = self._execute()

                self.assertEqual(status, ExitStatus.SUCCESS)
                self.assertEqual(self.stderr.getvalue(), "")
                self.assertEqual(self.stdout.getvalue(), "OK\n")

    def test_execute_fails_when_server_version_does_not_match(self):
        self.connection.default_response = self._json_response(
            StatusHTTP.OK,
            {
                "status": "OK",
                "serverVersion": {
                    "identifier": "1.2.4-beta5",
                },
            },
        )

        status = self._execute()

        self.assertEqual(status, ExitStatus.FAILURE)
        self.assertIn(
            "Expected 1.2.3-beta4 but received '1.2.4-beta5'",
            self.stderr.getvalue(),
        )
        self.assertEqual(self.stdout.getvalue(), "")

    def test_execute_fails_when_server_cannot_be_reached(self):
        self.connection.raise_on_send = ConnectionException(
            "Connection refused"
        )

        status = self._execute()

        self.assertEqual(status, ExitStatus.FAILURE)
        self.assertEqual(len(self.connection.sent_requests), 1)
        self.assertIn("Connection refused", self.stderr.getvalue())
        self.assertEqual(self.stdout.getvalue(), "")

    def test_execute_fails_when_server_returns_http_error(self):
        self.connection.default_response = self._json_response(
            StatusHTTP.INTERNAL_SERVER_ERROR,
            {"status": "Failure"},
        )

        status = self._execute()

        self.assertEqual(status, ExitStatus.FAILURE)
        self.assertIn("HTTP 500", self.stderr.getvalue())
        self.assertEqual(self.stdout.getvalue(), "")


if __name__ == "__main__":
    TestCase.run_tests()

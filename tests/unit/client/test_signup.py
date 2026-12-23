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
"""Unit tests for user sign-up requests."""

import json

from raven.fathom.base import HTTP_HEADER_CLIENT_AUTHENTICATION
from raven.fathom.base import MethodHTTP
from raven.fathom.base import ResponseHTTP, StatusHTTP
from raven.fathom.base import User
from raven.fathom.base import ConnectionException
from raven.fathom.base.testing import ConnectionHTTPMock
from raven.fathom.client.authentication import ClientAuthentication
from raven.fathom.client.locator import ServerLocator
from raven.fathom.client.signup import ResultStatus
from raven.fathom.client.signup import SignupConnectionException
from raven.fathom.client.signup import UserSignupRequest

from tests.unit import TestCase


class TestUserSignupRequest(TestCase):
    """Unit tests for the `UserSignupRequest` class."""

    def setUp(self):
        super().setUp()
        self.location = ServerLocator("fathom.example.com")
        self.location.port = 8443
        self.location.location = "/fathom"
        self.authentication = ClientAuthentication(
            username="existing-user",
            password="current-password",
        )
        self.user = User(identifier="new-user", password="new-password")
        self.connection = ConnectionHTTPMock.instance()

    def _request(self) -> UserSignupRequest:
        return UserSignupRequest(
            self.location,
            self.authentication,
            self.user,
        )

    def _set_json_response(self, data: dict):
        self.connection.default_response = ResponseHTTP(
            StatusHTTP.OK,
            {"Content-Type": "application/json"},
            json.dumps(data).encode("UTF-8"),
        )

    def test_send_configures_and_sends_post_request(self):
        self._set_json_response({
            "status": "OK",
            "message": "User signed up",
        })

        result = self._request().send()

        self.assertEqual(len(self.connection.sent_requests), 1)
        http_request = self.connection.sent_requests[0]
        self.assertEqual(http_request.method, MethodHTTP.POST)
        self.assertEqual(
            str(http_request.url),
            "https://fathom.example.com:8443/fathom/api/v1/user/signup",
        )
        self.assertIn(
            HTTP_HEADER_CLIENT_AUTHENTICATION,
            http_request.get_headers(),
        )
        self.assertEqual(
            http_request.get_headers()["Content-Type"],
            "application/json",
        )
        body = http_request.get_body()
        self.assertIsNotNone(body)
        assert body is not None
        self.assertEqual(json.loads(body), {
            "set_password": "new-password",
        })
        self.assertEqual(result.status, ResultStatus.OK)
        self.assertEqual(result.message, "User signed up")

    def test_send_returns_reported_result_status(self):
        for status in ResultStatus:
            with self.subTest(status=status):
                self._set_json_response({
                    "status": status,
                    "message": "Server message",
                })

                result = self._request().send()
                self.assertEqual(result.status, status)
                self.assertEqual(result.message, "Server message")

    def test_send_uses_empty_message_when_response_omits_it(self):
        self._set_json_response({"status": "OK"})

        result = self._request().send()

        self.assertEqual(result.message, "")

    def test_send_rejects_response_without_status(self):
        self._set_json_response({"message": "Missing status"})

        with self.assertRaisesRegex(
            SignupConnectionException,
            "Server did not specify result status",
        ):
            self._request().send()

    def test_send_rejects_unknown_response_status(self):
        self._set_json_response({"status": "Unknown"})

        with self.assertRaisesRegex(
            SignupConnectionException,
            "Received unexpected status 'Unknown'",
        ):
            self._request().send()

    def test_send_translates_authentication_encoding_errors(self):
        self.authentication.username = ""

        with self.assertRaises(SignupConnectionException) as raised:
            self._request().send()

        self.assertIn("send user sign-up request", str(raised.exception))
        self.assertEqual(self.connection.sent_requests, [])

    def test_send_translates_connection_errors(self):
        error = ConnectionException("Connection failed")
        self.connection.raise_on_send = error

        with self.assertRaises(SignupConnectionException) as raised:
            self._request().send()

        self.assertIs(raised.exception.__cause__, error)
        self.assertIn("send user sign-up request", str(raised.exception))

    def test_send_translates_response_decode_errors(self):
        self.connection.default_response = ResponseHTTP(
            StatusHTTP.OK,
            {"Content-Type": "application/json"},
            b"not-json",
        )

        with self.assertRaises(SignupConnectionException) as raised:
            self._request().send()

        self.assertIn("decode the server response", str(raised.exception))


if __name__ == "__main__":
    TestCase.run_tests()

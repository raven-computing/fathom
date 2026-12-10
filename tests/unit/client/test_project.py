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
"""Unit tests for the client project module."""

from raven.fathom.client import Project

from tests.unit import TestCase


class TestProject(TestCase):
    """Tests for the public client Project class."""

    def test_accepts_maximum_field_lengths(self):
        value = "a" * 256
        project = Project(
            identifier=value,
            name=value,
            description=value,
            version=value,
        )

        self.assertEqual(project.identifier, value)
        self.assertEqual(project.name, value)
        self.assertEqual(project.description, value)
        self.assertEqual(project.version, value)

    def test_accepts_supported_identifier_characters(self):
        project = Project("Az09._-")

        self.assertEqual(project.identifier, "Az09._-")

    def test_rejects_unsupported_identifier_characters(self):
        for identifier in ("project/name", "project name", "project🙂"):
            with self.subTest(identifier=identifier):
                with self.assertRaises(ValueError):
                    Project(identifier)

    def test_rejects_fields_over_maximum_length(self):
        with self.assertRaises(ValueError):
            Project("a" * 257)

        for field_name in ("name", "description", "version"):
            with self.subTest(field_name=field_name):
                with self.assertRaises(ValueError):
                    Project("project", **{field_name: "a" * 257})

    def test_rejects_invalid_values_assigned_after_initialization(self):
        project = Project("project")

        with self.assertRaises(ValueError):
            project.identifier = "invalid identifier"
        with self.assertRaises(ValueError):
            project.name = "a" * 257
        with self.assertRaises(ValueError):
            project.description = "a" * 257
        with self.assertRaises(ValueError):
            project.version = "a" * 257


if __name__ == "__main__":
    TestCase.run_tests()

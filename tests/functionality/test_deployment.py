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
"""Functionality tests for the deployment feature."""

from raven.fathom.base import Project
from raven.fathom.base import File
from raven.fathom.base import MethodHTTP, RequestHTTP, StatusHTTP, URL
from raven.fathom.client.cli import ExitStatus
from raven.fathom.client.config import ProjectConfiguration
from raven.fathom.server.core.config import ConfigurationManager
from raven.fathom.server.core.config import ServerConfiguration
from raven.fathom.server.domain.deployment import (
    LATEST_LINKAGE_SYMLINK_FILENAME
)

from tests.functionality import TestCase
from tests.fixtures import ProjectFixture, ConfigurationFixture


# pylint: disable=invalid-name

LEAVE_UNCHANGED = None


class TestDeployment(TestCase, ProjectFixture, ConfigurationFixture):
    """Functionality test case to test that the client can deploy resources.

    Tests here verify the end-to-end behaviour of the `deploy` CLI command,
    covering successful deployments as well as various failure conditions.
    """

    def setUp(self):
        super().setUp()
        self.client.env.cwd /= self.project.identifier
        self.project_build_dir = File(self.client.env.cwd / "build")
        self.set_up_project_files(
            self.project_build_dir
        )
        self.client.set_up_configuration_files(
            self.configuration_user,
            self.configuration_project
        )
        self.server.set_up_configuration_files()

    def assertProjectIsDeployedOnServer(self, deployed_project: Project):
        """Asserts that content from the specified project's build directory
        on the client side was fully deployed to the server's site
        target directory.
        """
        project_src_dir = self.get_project_resource_directory()
        config = self.server.get_configuration()
        assert deployed_project.version is not None
        deployed_project_dir = (
            self.get_server_directory()
            / config[ServerConfiguration.SERVER.DEPLOYMENT_SITE_DIRECTORY]
            / deployed_project.identifier
            / deployed_project.version.identifier
        )
        expected_files = set(
            str(file.path.relative_to(project_src_dir))
            for file in project_src_dir.list_all_files()
        )
        self.assertDirectoryExists(deployed_project_dir)
        self.assertDirectoryContent(
            deployed_project_dir,
            expected_files,
            include_subdirectories=True
        )

    def test_client_can_deploy_resources(self):
        self.client.execute("deploy")

        self.assertClientSuccess()
        self.assertClientStdoutContains("Deployment successful")
        self.assertServerIsRunning()
        self.assertProjectIsDeployedOnServer(self.project)

    def test_deployed_resources_are_served_from_configured_site_path(self):
        server_config = (
            ConfigurationManager().create_default_server_config()
        )
        server_config[
            ServerConfiguration.SERVER.DEPLOYMENT_SITE_SERVING_ENABLED
        ] = True
        self.server.save_server_configuration(server_config)
        self.server.restart()

        self.client.execute("deploy")
        self.assertClientSuccess()

        project = self.project
        assert project.version is not None
        url = URL(
            f"http://localhost:{self.server.get_default_port()}"
            f"/site/{project.identifier}/{project.version.identifier}"
            "/index.html"
        )
        response = RequestHTTP(MethodHTTP.GET, url).send()

        self.assertEqual(200, response.status)
        self.assertIn("This is a test project", response.get_body_text())

    def test_deployed_directory_url_redirects_to_trailing_slash(self):
        server_config = (
            ConfigurationManager().create_default_server_config()
        )
        server_config[
            ServerConfiguration.SERVER.DEPLOYMENT_SITE_SERVING_ENABLED
        ] = True
        self.server.save_server_configuration(server_config)
        self.server.restart()

        self.client.execute("deploy")
        self.assertClientSuccess()

        project = self.project
        assert project.version is not None
        path = (
            f"/site/{project.identifier}/{project.version.identifier}"
        )
        url = URL(
            f"http://localhost:{self.server.get_default_port()}{path}"
        )
        request = RequestHTTP.get(url)
        request.follow_redirects = False
        response = request.send()

        self.assertEqual(StatusHTTP.MOVED_PERMANENTLY, response.status)
        location = response.get_headers().get("Location")
        assert location is not None
        self.assertTrue(location.endswith(path + "/"))

    def test_deployed_resources_are_not_served_by_default(self):
        self.client.execute("deploy")
        self.assertClientSuccess()

        project = self.project
        assert project.version is not None
        url = URL(
            f"http://localhost:{self.server.get_default_port()}"
            f"/site/{project.identifier}/{project.version.identifier}"
            "/index.html"
        )
        response = RequestHTTP(MethodHTTP.GET, url).send()

        self.assertEqual(404, response.status)

    def test_client_cannot_overwrite_existing_deployment_by_default(self):
        self.client.execute("deploy")

        self.assertClientSuccess()
        self.assertProjectIsDeployedOnServer(self.project)

        self.client.execute("deploy")

        self.assertClientFailure()
        self.assertClientStdoutContains("Deployment has failed")
        self.assertClientStdoutContains("that version is already deployed")
        self.assertProjectIsDeployedOnServer(self.project)

    def test_client_can_overwrite_existing_deployment_with_cli_option(self):
        self.client.execute("deploy")

        self.assertClientSuccess()
        self.assertProjectIsDeployedOnServer(self.project)

        self.client.execute("deploy", "--overwrite-existing")

        self.assertClientSuccess()
        self.assertClientStdoutContains("Deployment successful")
        self.assertProjectIsDeployedOnServer(self.project)

    def test_when_deploying_resources_linkage_symlinks_are_updated(self):
        project_v1 = self.project_v1
        self.client.execute("deploy")

        project_v2 = self.project_v2
        project_config = self.configuration_project
        assert project_v2.version is not None
        project_config[ProjectConfiguration.PROJECT.VERSION] = (
            project_v2.version.identifier
        )
        self.client.save_project_configuration(project_config)
        server_config = self.server.get_configuration()

        self.client.execute("deploy")

        self.assertClientSuccess()
        self.assertProjectIsDeployedOnServer(project_v1)
        self.assertProjectIsDeployedOnServer(project_v2)
        linkage_file = (
            File(self.server.env.cwd)
            / server_config.get_required_value(
                ServerConfiguration.SERVER.DEPLOYMENT_SITE_DIRECTORY
            )
            / project_v2.identifier
            / LATEST_LINKAGE_SYMLINK_FILENAME
        )
        self.assertFileExists(linkage_file)
        linkage_target = linkage_file.resolve_symbolic_links()
        self.assertEqual(project_v2.version.identifier, linkage_target.name)
        self.assertDirectoryExists(linkage_target)

    def test_client_with_invalid_username_is_rejected(self):
        config = self.configuration_user
        self.client.set_authentication_in(
            config, username="unknown-user", password=LEAVE_UNCHANGED
        )
        self.client.save_user_configuration(config)

        self.client.execute("deploy")

        self.assertClientExitStatus(ExitStatus.FAILURE)

    def test_client_with_invalid_password_credentials_is_rejected(self):
        config = self.configuration_user
        self.client.set_authentication_in(
            config, username=LEAVE_UNCHANGED, password="invalid-password"
        )
        self.client.save_user_configuration(config)

        self.client.execute("deploy")

        self.assertClientExitStatus(ExitStatus.FAILURE)

    def test_client_using_invalid_project_name_is_rejected(self):
        config = self.configuration_project
        config[ProjectConfiguration.PROJECT.IDENTIFIER] = "invalid-project-id"
        config[ProjectConfiguration.PROJECT.NAME] = "Unknown Project"
        config[ProjectConfiguration.PROJECT.DESCRIPTION] = "I don't know"
        self.client.save_project_configuration(config)

        self.client.execute("deploy")

        self.assertClientExitStatus(ExitStatus.FAILURE)

    def test_client_fails_gracefully_when_server_unavailable(self):
        self.server.shutdown()

        self.client.execute("deploy")

        self.assertClientExitStatus(ExitStatus.SERVER_UNREACHABLE)

    def test_client_with_missing_project_config_fails_gracefully(self):
        self.client.get_project_configuration_file().remove()

        self.client.execute("deploy")

        self.assertClientExitStatus(ExitStatus.FAILURE)

    def test_client_with_invalid_assets_path_is_rejected(self):
        config = self.configuration_project
        config[ProjectConfiguration.PROJECT.ASSETS] = "something_invalid"
        self.client.save_project_configuration(config)

        self.client.execute("deploy")

        self.assertClientExitStatus(ExitStatus.FAILURE)
        self.assertClientStdoutContains(
            "Failed to load documentation resources "
            "from project assets directory",
        )

    def test_client_can_deploy_using_cli_credential_arguments(self):
        config = self.configuration_user
        self.client.set_authentication_in(
            config, "wrong-user", "wrong-password"
        )
        self.client.save_user_configuration(config)

        self.client.execute(
            "--user", "alpha", "--password", "alpha", "deploy"
        )

        self.assertClientSuccess()
        self.assertProjectIsDeployedOnServer(self.project)

    def test_client_cannot_deploy_using_system_user_credentials(self):
        config = self.configuration_user
        self.client.set_authentication_in(
            config, "fathom", "fathom"
        )
        self.client.save_user_configuration(config)

        self.client.execute("deploy")

        self.assertClientExitStatus(ExitStatus.FAILURE)

    def test_server_cli_permission_controls_deployment_overwrite(self):
        self.client.execute("deploy")
        self.assertClientSuccess()

        self.client.execute(
            "manage", "user", "permission", "set",
            "alpha", "allow_overwrite", "off"
        )
        self.assertClientSuccess()

        self.client.execute(
            "manage", "user", "permission", "get", "alpha", "allow_overwrite"
        )
        self.assertClientSuccess()
        self.assertClientStdoutContains("alpha")
        self.assertClientStdoutContains("Off")

        self.client.execute("deploy", "--overwrite-existing")
        self.assertClientFailure()
        self.assertClientStdoutContains(
            "does not have permission to overwrite"
        )

        self.client.execute(
            "manage", "user", "permission", "set",
            "alpha", "allow_overwrite", "YeS"
        )
        self.assertClientSuccess()

        self.client.execute(
            "manage", "user", "permission", "get", "alpha", "allow_overwrite"
        )
        self.assertClientSuccess()
        self.assertClientStdoutContains("alpha")
        self.assertClientStdoutContains("On")

        self.client.execute("deploy", "--overwrite-existing")
        self.assertClientSuccess()
        self.assertClientStdoutContains("Deployment successful")


if __name__ == "__main__":
    TestCase.run_tests()

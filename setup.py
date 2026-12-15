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
"""The Fathom application. This setup.py handles all components."""

import os
import sys

from setuptools import setup, find_namespace_packages


COMPONENT_ROOT = os.path.abspath(os.path.dirname(__file__))

with open(os.path.join(COMPONENT_ROOT, "VERSION"), encoding="UTF-8") as f:
    VERSION = f.read().strip()
    VERSION_PY = VERSION.replace(
        "-dev", ".dev0"
    ).replace(
        "-alpha", "a"
    ).replace(
        "-beta", "b"
    )


build_target = os.environ.get("FATHOM_BUILD_TARGET")
if build_target is None:
    print("Error: Missing build target argument")
    print("Set the FATHOM_BUILD_TARGET environment variable to a target name")
    print("Valid values are: 'base', 'client', 'server'")
    sys.exit(1)

PACKAGE_NAME = f"raven-fathom-{build_target}"

install_requires = []  # Dependencies common to all packages
entry_points = {}
exclude_namespaces = []
package_data = {}

if build_target == "base":
    exclude_namespaces.extend([
        "raven.fathom.client", "raven.fathom.client.*",
        "raven.fathom.server", "raven.fathom.server.*",
        "raven.fathom.base.testing", "raven.fathom.base.testing.*",
    ])
elif build_target == "client":
    exclude_namespaces.extend([
        "raven.fathom.base", "raven.fathom.base.*",
        "raven.fathom.server", "raven.fathom.server.*",
    ])
    install_requires.extend([
        "raven-fathom-base>=0.0.1",
    ])
    entry_points["console_scripts"] = [
        "fathom=raven.fathom.client.cli.application:main",
    ]
elif build_target == "server":
    exclude_namespaces.extend([
        "raven.fathom.base", "raven.fathom.base.*",
        "raven.fathom.client", "raven.fathom.client.*",
    ])
    install_requires.extend([
        "raven-fathom-base>=0.0.1",
        "CherryPy==18.10.0",
        "jsonschema==4.26.0",
        "peewee==4.4.0",
    ])
    entry_points["console_scripts"] = [
        "fathom-server=raven.fathom.server:main"
    ]
    package_data["raven.fathom.server.schemas"] = ["*.json"]
else:
    print(f"Error: Unknown build target argument: '{build_target}'")
    sys.exit(1)

README = ""
PYPI_MD = f"pkg/whl/pypi-{build_target}.md"
with open(os.path.join(COMPONENT_ROOT, PYPI_MD), encoding="UTF-8") as f:
    README = f.read()

namespace_packages = find_namespace_packages(
    include=("raven.*",),
    exclude=exclude_namespaces
)


setup(
    name=PACKAGE_NAME,
    version=VERSION_PY,
    description="Manage the Release of Documentation",
    long_description=README,
    long_description_content_type="text/markdown",
    project_urls={
        "Documentation": f"https://docs.raven-computing.com/fathom/{VERSION}",
        "Repository": "https://github.com/raven-computing/fathom",
        "Issues": "https://github.com/raven-computing/fathom/issues",
    },
    author="Phil Gaiser",
    author_email="phil.gaiser@raven-computing.com",
    license="Apache-2.0",
    packages=namespace_packages,
    package_data=package_data,
    classifiers=[
        "Development Status :: 4 - Beta",
        "Programming Language :: Python :: 3",
        "Operating System :: OS Independent",
    ],
    entry_points=entry_points,
    python_requires=">=3.11",
    install_requires=install_requires,
)

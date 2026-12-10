#!/bin/bash
# Build the Fathom server Debian meta-package.
#
# All Debian package source files live in pkg/deb/. The build is run
# from a self-contained staging directory inside the build tree so that the
# source tree is never modified and all debhelper-generated files remain
# within the build directory.

USAGE="Usage: pkg/build.sh [--wheel-dir <PATH>]";

wheel_dir="build/dist";

while (( $# > 0 )); do
  case "$1" in
    --wheel-dir)
    if (( $# < 2 )); then
      echo "Missing value for --wheel-dir" >&2;
      exit 2;
    fi
    wheel_dir="$2";
    shift 2;
    ;;
    -\?|--help)
    echo "${USAGE}";
    exit 0;
    ;;
    *)
    echo "Unknown argument: '$1'" >&2;
    echo "${USAGE}" >&2;
    exit 2;
    ;;
  esac
done

if ! source ".global.sh"; then
  echo "ERROR: Failed to source globals.";
  exit 1;
fi

if ! command -v dpkg-buildpackage >/dev/null 2>&1; then
  logE "Missing dpkg-buildpackage. Install the Debian development tools.";
  exit 1;
fi

project_version="$(tr -d '[:space:]' < VERSION)";
wheel_version="${project_version/-dev/.dev0}";
wheel_version="${wheel_version/-alpha/a}";
wheel_version="${wheel_version/-beta/b}";
if [[ "${project_version}" == *-alpha ]]; then
  wheel_version="${project_version%-alpha}a0";
elif [[ "${project_version}" == *-beta ]]; then
  wheel_version="${project_version%-beta}b0";
fi
debian_version="$(dpkg-parsechangelog --file pkg/deb/changelog -S Version)";
expected_debian_version="${project_version/-dev/~dev}";
expected_debian_version="${expected_debian_version/-alpha/~alpha}";
expected_debian_version="${expected_debian_version/-beta/~beta}";
if [ "${debian_version}" != "${expected_debian_version}" ]; then
  logE "pkg/deb/changelog version '${debian_version}' does not match " \
       "expected Debian version '${expected_debian_version}'.";

  exit 1;
fi

base_wheel="${wheel_dir}/raven_fathom_base-${wheel_version}-py3-none-any.whl";
server_wheel="${wheel_dir}/raven_fathom_server-${wheel_version}-py3-none-any.whl";
for wheel in "${base_wheel}" "${server_wheel}"; do
  if [ ! -f "${wheel}" ]; then
    logE "Required Fathom wheel is missing: ${wheel}";
    logE "Build the Python distributions first with build.sh.";
    exit 1;
  fi
done

# Prepare a fresh, fully self-contained staging directory.
#
# dpkg-buildpackage requires a 'debian/' subdirectory in its working
# directory, so we copy pkg/deb/ there.
#
# The debian/rules file and fathom-server.install reference paths of the
# form 'pkg/deb/<file>' relative to the working directory, so we
# reproduce that sub-path inside the staging directory as well. This keeps
# the rules and install files unchanged while isolating the build entirely
# within the build tree.
staging="build/deb/stage";
rm -rf "${staging}";
mkdir -p "${staging}";

cp -r pkg/deb "${staging}/debian";
mkdir -p "${staging}/pkg";
cp -r pkg/deb "${staging}/pkg/deb";
cp -r man "${staging}/man";

# Copy the wheels into the staging area and pass the path as an absolute
# path so it remains valid regardless of the working directory.
staging_wheels="${staging}/build/deb/wheels";
mkdir -p "${staging_wheels}";
cp "${base_wheel}" "${server_wheel}" "${staging_wheels}/";
abs_wheel_dir="$(readlink -f "${staging_wheels}")";

# Run the build from within the staging directory.
# dpkg-buildpackage places the resulting .deb, .buildinfo, and .changes in
# the parent directory of the working directory, i.e. build/deb/.
(
  cd "${staging}";
  FATHOM_DEBIAN_WHEEL_DIR="${abs_wheel_dir}" \
      dpkg-buildpackage --build=binary --unsigned-source --unsigned-changes;
)

mkdir -p build/dist;
deb_file="build/deb/fathom-server_${debian_version}_all.deb";
if [ ! -f "${deb_file}" ]; then
  logE "Expected package was not created: ${deb_file}";
  exit 1;
fi
for artifact_type in deb buildinfo changes; do
  artifact="build/deb/fathom-server_${debian_version}_all.${artifact_type}";
  if [ -f "${artifact}" ]; then
    mv "${artifact}" build/dist/;
  fi
done

dist_deb="build/dist/$(basename "${deb_file}")";
logI "Built Debian package: ${dist_deb}";

if command -v lintian &> /dev/null; then
  logI "Performing package checks";
  if ! lintian --suppress-tags maintainer-script-calls-systemctl \
      --tag-display-limit 0 "${dist_deb}"; then

    logE "Package checks failed";
    exit 1;
  fi
else
  logW "Lintian is not available. Skipping package checks.";
fi

exit 0;

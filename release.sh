#!/bin/bash
# Release script for the Fathom application.

USAGE="Usage: release.sh [options]";

HELP_TEXT=$(cat << EOS
Handles release versions of the Fathom application.

${USAGE}

Run this script from a development version on the master branch to create a
release candidate. The release candidate is committed and pushed to the staging
branch. After the staged packages have been inspected, run this script again
from the staging branch to merge the release into master and create its tag.

Options:

  [--bump-version] <IDENT> Bump the project version, where IDENT is either 'M'
                           for major, 'm' for minor or 'p' for patch. A commit
                           containing the version change is created.

  [--cancel]               Cancel a staged release by deleting the staging
                           branch locally and at the remote.

  [-?|--help]              Show this help message.
EOS
)

ARG_BUMP_VERSION=false;
ARG_CANCEL=false;
ARG_SHOW_HELP=false;

arg_check_optarg=false;
arg_optarg_required="";
arg_opt_arg="";

for arg in "$@"; do
  if [[ $arg_check_optarg == true ]]; then
    arg_check_optarg=false;
    if [[ "$arg" != -* ]]; then
      arg_opt_arg="$arg";
      arg_optarg_required="";
      shift;
      continue;
    fi
  fi
  if [ -n "$arg_optarg_required" ]; then
    echo "Missing required option argument '${arg_optarg_required}'";
    exit 1;
  fi
  case $arg in
    --bump-version)
    ARG_BUMP_VERSION=true;
    arg_check_optarg=true;
    arg_optarg_required="IDENT";
    shift
    ;;
    --cancel)
    ARG_CANCEL=true;
    shift
    ;;
    -\?|--help)
    ARG_SHOW_HELP=true;
    shift
    ;;
    *)
    echo "Unknown argument: '$arg'";
    echo "$USAGE";
    echo "";
    echo "Run 'release.sh --help' for more information";
    exit 1;
    ;;
  esac
done

if [ -n "$arg_optarg_required" ]; then
  echo "Missing required option argument '${arg_optarg_required}'";
  exit 1;
fi

if [[ $ARG_BUMP_VERSION == true && $ARG_CANCEL == true ]]; then
  echo "Options '--bump-version' and '--cancel' cannot be used together";
  echo "$USAGE";
  exit 1;
fi

if [[ $ARG_SHOW_HELP == true ]]; then
  echo "$HELP_TEXT";
  exit 0;
fi

if ! source ".global.sh"; then
  echo "ERROR: Failed to source .global.sh" >&2;
  exit 1;
fi

if ! command -v dpkg-parsechangelog &> /dev/null; then
  logE "Required command 'dpkg-parsechangelog' is not available";
  exit 1;
fi

git_current_status=$(git status --porcelain);
if [ -n "$git_current_status" ]; then
  logW "You have uncommitted or unstaged changes in your working tree.";
  logW "Please first commit or discard the following changes:";
  echo "$git_current_status";
  exit 1;
fi

readonly FILE_VERSION="VERSION";
readonly FILE_CHANGELOG="CHANGELOG.md";
readonly FILE_DEBIAN_CHANGELOG="pkg/deb/changelog";
readonly FILE_FATHOM_CONFIG="docs/fathom.cfg";
readonly FILE_SYSTEMD_SERVICE="pkg/deb/fathom-server.service";
readonly STAGING_BRANCH="staging";
readonly SRC_REPO_URL="https://github.com/raven-computing/fathom";

VERSION="";
VERSION_BASE="";
VERSION_EXTENSION="";
NEW_VERSION="";
NEW_VERSION_BASE="";

function prompt_confirmation() {
  prompt="$(echo -e "[${_CYAN}INPUT${_NC}] ")";
  local answer="";
  read -e -r -p "$prompt" answer;
  case "$answer" in
    1|YES|yes|Yes|Y|y|true|True)
    return 0;
    ;;
    *)
    return 1;
    ;;
  esac
}

function read_version() {
  if [ ! -r "$FILE_VERSION" ]; then
    logE "Version file '${FILE_VERSION}' is missing.";
    exit 1;
  fi
  VERSION=$(head -n 1 "$FILE_VERSION");
  VERSION_BASE="${VERSION%%-*}";
  local version_re="^[0-9]+\.[0-9]+\.[0-9]+(-(dev|alpha[0-9]*|beta[0-9]+))?$";
  if ! [[ $VERSION =~ $version_re ]]; then
    logW "Version specified in file '${FILE_VERSION}' has an invalid format. Abort.";
    exit 1;
  fi
  VERSION_EXTENSION="${VERSION#"$VERSION_BASE"}";
}

function update_version() {
  local version_change_index="$1";
  local extension="$2";
  local version_array=( ${VERSION_BASE//./ } );
  if [ -n "$version_change_index" ]; then
    local version_new_value=$(( ${version_array[$version_change_index]} + 1 ));
    version_array[version_change_index]="$version_new_value";
    while (( version_change_index < 2 )); do
      ((++version_change_index));
      version_array[version_change_index]="0";
    done
  fi
  NEW_VERSION_BASE="${version_array[0]}.${version_array[1]}.${version_array[2]}";
  NEW_VERSION="${NEW_VERSION_BASE}${extension}";
}

function update_beta_version() {
  local beta_number="${VERSION_EXTENSION#-beta}";
  NEW_VERSION_BASE="$VERSION_BASE";
  NEW_VERSION="${VERSION_BASE}-beta$((beta_number + 1))";
}

function write_debian_changelog() {
  local changelog_state="$1";
  local changelog_content="";
  if [[ "$changelog_state" == "development" ]]; then
    changelog_content="  * This is a development version.";
  elif [[ "$changelog_state" == "release" ]]; then
    if [[ "$NEW_VERSION" =~ -(alpha|beta)[0-9]*$ ]]; then
      changelog_content="  * This is a pre-release version.";
    else
      changelog_content="  * This is a release version.";
    fi
  else
    logE "Unknown Debian changelog state '${changelog_state}'";
    exit 1;
  fi

  local debian_version="${NEW_VERSION/-dev/~dev}";
  debian_version="${debian_version/-alpha/~alpha}";
  debian_version="${debian_version/-beta/~beta}";
  local current_debian_version="";
  if [ -r "$FILE_DEBIAN_CHANGELOG" ]; then
    current_debian_version=$(dpkg-parsechangelog \
      --file "$FILE_DEBIAN_CHANGELOG" \
      -S Version 2>/dev/null);
  fi
  local changelog_date;
  changelog_date=$(LC_ALL=C date -u "+%a, %d %b %Y 00:00:00 +0000");
  local changelog_tmp="${FILE_DEBIAN_CHANGELOG}.tmp";
  {
    printf 'fathom-server (%s) unstable; urgency=medium\n\n' "$debian_version";
    printf '%s\n\n' "$changelog_content";
    printf ' -- Raven Computing <info@raven-computing.com>  %s\n\n' "$changelog_date";
    if [ "$current_debian_version" == "$debian_version" ]; then
      # Skip the replaced top entry and preserve the remaining changelog history.
      awk 'NR > 1 && /^fathom-server \([^)]*\) / { keep = 1; } keep { print; }' \
        "$FILE_DEBIAN_CHANGELOG";
    else
      cat "$FILE_DEBIAN_CHANGELOG";
    fi
  } > "$changelog_tmp";
  mv "$changelog_tmp" "$FILE_DEBIAN_CHANGELOG";
}

function write_version() {
  local changelog_state="$1";
  echo -n "$NEW_VERSION" > "$FILE_VERSION";
  sed -i "s/^version=.*/version=${NEW_VERSION}/" "$FILE_FATHOM_CONFIG";
  sed -i "s/${VERSION//./\\.}/${NEW_VERSION}/" "$FILE_SYSTEMD_SERVICE";
  write_debian_changelog "$changelog_state";
}

function commit_version_change() {
  git add "$FILE_VERSION" "$FILE_DEBIAN_CHANGELOG" "$FILE_FATHOM_CONFIG" "$FILE_SYSTEMD_SERVICE";
  if ! git commit -m "$1" --no-signoff; then
    logE "Failed to commit changes";
    exit 1;
  fi
}

function commit_release_candidate() {
  read_version;
  if [[ "$VERSION_EXTENSION" == "-dev" ]]; then
    update_version "" "";
  elif [[ "$VERSION_EXTENSION" =~ ^-beta[0-9]+$ ]]; then
    NEW_VERSION="$VERSION";
    NEW_VERSION_BASE="$VERSION_BASE";
  else
    logW "Version ${VERSION} is neither a development version nor a beta version. Abort.";
    exit 1;
  fi
  if [ -r "$FILE_CHANGELOG" ]; then
    local changelog_top=$(head -n 1 "$FILE_CHANGELOG");
    if [[ "$changelog_top" != "#### ${NEW_VERSION}" ]]; then
      echo "Warning: No log entry found for the new version at the top of the changelog.";
      echo "Missing entry for version $NEW_VERSION";
      echo "Please check file '${FILE_CHANGELOG}'";
      exit 1;
    fi
  fi
  if [ -r "$FILE_RELEASE_NOTES" ]; then
    local release_notes_top=$(head -n 1 "$FILE_RELEASE_NOTES");
    if [[ "$release_notes_top" != "#### Release notes:" ]]; then
      echo "Malformed release notes file.";
      echo "Please check file '${FILE_RELEASE_NOTES}'";
      exit 1;
    fi
    local release_notes_bottom=$(tail -n 1 "$FILE_RELEASE_NOTES");
    if [[ "$release_notes_bottom" != *"/blob/v${NEW_VERSION}/CHANGELOG.md)." ]]; then
      echo "Release notes file is referring to wrong version.";
      echo "Please check file '${FILE_RELEASE_NOTES}'";
      exit 1;
    fi
  fi
  logI "You are about to create a release candidate for version ${NEW_VERSION}";
  logI "Do you want to continue? (y/N)";
  if ! prompt_confirmation; then
    logI "Abort";
    exit 2;
  fi
  if git show-ref --verify --quiet "refs/heads/${STAGING_BRANCH}" \
    || git ls-remote --exit-code --heads origin "$STAGING_BRANCH" &> /dev/null; then

    logW "Branch '${STAGING_BRANCH}' already exists.";
    logW "A release candidate has already been prepared.";
    logW "Delete the staging branch to cancel it, or confirm the release from that branch.";
    exit 1;
  fi
  if ! git checkout -b "$STAGING_BRANCH"; then
    logE "Failed to create '${STAGING_BRANCH}' branch";
    exit 1;
  fi
  if [[ "$NEW_VERSION" != "$VERSION" ]]; then
    logI "Setting version to ${NEW_VERSION}";
  else
    logI "Keeping beta release version ${NEW_VERSION}";
  fi
  write_version "release";
  commit_version_change "Release v${NEW_VERSION}";
  logI "Pushing staging branch";
  if ! git push --set-upstream origin "$STAGING_BRANCH"; then
    logE "Failed to push changes";
    exit 1;
  fi

  local workflow_label="Staging Workflow";
  local workflow_url="${SRC_REPO_URL}/actions/workflows/staging.yaml";
  local workflow_link="\e]8;;${workflow_url}\e\\\\${workflow_label}\e]8;;\e\\\\";
  echo "";
  logI "The release candidate for v${NEW_VERSION} has been prepared.";
  logI "The current branch is '${STAGING_BRANCH}'.";
  logI "You can now perform manual checks and inspect packages at:";
  logI "Check the ${workflow_link}.";
  echo "";
  logI "To CANCEL the release, run the release.sh script with the --cancel option.";
  logI "To CONFIRM the release, run the release.sh again from the staging branch.";
  echo "";
}

function commit_release() {
  read_version;
  if [ -n "$VERSION_EXTENSION" ] \
    && ! [[ "$VERSION_EXTENSION" =~ ^-beta[0-9]+$ ]]; then

    logW "Version ${VERSION} is not a final or beta release version. Abort.";
    exit 1;
  fi

  logI "You are about to release version ${VERSION} of Fathom";
  logI "Do you confirm that this version should be released? (y/N)";
  if ! prompt_confirmation; then
    logI "Abort";
    exit 2;
  fi
  if ! git pull --ff-only origin "$STAGING_BRANCH"; then
    logE "Failed to sync staging branch";
    exit 1;
  fi
  if ! git checkout master; then
    logE "Failed to switch to master branch";
    exit 1;
  fi
  if ! git pull --ff-only; then
    logE "Failed to sync master branch";
    exit 1;
  fi

  local release_tag="v${VERSION}";
  if [ -n "$(git tag -l "$release_tag")" ]; then
    logE "A commit tag '${release_tag}' already exists";
    exit 1;
  fi
  logI "Merging staging branch into master";
  if ! git merge --no-ff -m "Release v${VERSION}" --no-signoff "$STAGING_BRANCH"; then
    logE "Failed to merge staging branch";
    exit 1;
  fi
  logI "Creating signed tag $release_tag";
  if ! git tag -s -m "Release v${VERSION}" "$release_tag"; then
    logE "Failed to create signed release tag";
    exit 1;
  fi

  logI "Preparing next version";
  if [[ "$VERSION_EXTENSION" =~ ^-beta[0-9]+$ ]]; then
    update_beta_version;
  else
    update_version "2" "-dev";
  fi
  write_version "development";
  commit_version_change "Bump version to ${NEW_VERSION}";

  logI "Pushing release";
  if ! git push origin master "$release_tag"; then
    logE "Failed to push release";
    exit 1;
  fi
  logI "Deleting staging branch";
  if ! git push origin --delete "$STAGING_BRANCH"; then
    logE "Failed to delete remote staging branch";
    exit 1;
  fi
  if ! git branch -D "$STAGING_BRANCH"; then
    logE "Failed to delete local staging branch";
    exit 1;
  fi
  if ! git fetch --prune; then
    logE "Failed to sync";
    exit 1;
  fi

  echo "";
  logI "Fathom v${VERSION} has been released.";
  echo "";
}

function cancel_release() {
  if [[ "$CURRENT_BRANCH" != "master" && "$CURRENT_BRANCH" != "$STAGING_BRANCH" ]]; then
    logW "Can only cancel a release from within the 'master' or '${STAGING_BRANCH}' branch.";
    exit 1;
  fi

  local remote_refs="";
  if ! remote_refs=$(git ls-remote --heads origin "$STAGING_BRANCH"); then
    logE "Failed to check for remote staging branch";
    exit 1;
  fi

  local remote_exists=false;
  local local_exists=false;
  if [ -n "$remote_refs" ]; then
    remote_exists=true;
  fi
  if git show-ref --verify --quiet "refs/heads/${STAGING_BRANCH}"; then
    local_exists=true;
  fi

  if [[ "$remote_exists" == false && "$local_exists" == false ]]; then
    logW "No staged release found.";
    exit 1;
  fi

  logI "You are about to cancel the staged release.";
  logI "Do you want to continue? (y/N)";
  if ! prompt_confirmation; then
    logI "Abort";
    exit 2;
  fi

  if [[ "$CURRENT_BRANCH" == "$STAGING_BRANCH" ]]; then
    if ! git checkout master; then
      logE "Failed to switch to master branch";
      exit 1;
    fi
  fi

  if [[ "$remote_exists" == true ]]; then
    logI "Deleting remote staging branch";
    if ! git push origin --delete "$STAGING_BRANCH"; then
      logE "Failed to delete remote staging branch";
      exit 1;
    fi
  fi
  if [[ "$local_exists" == true ]]; then
    logI "Deleting local staging branch";
    if ! git branch -D "$STAGING_BRANCH"; then
      logE "Failed to delete local staging branch";
      exit 1;
    fi
  fi
  if ! git fetch --prune; then
    logE "Failed to sync";
    exit 1;
  fi

  echo "";
  logI "The staged release has been cancelled.";
  echo "";
}

function bump_version() {
  local ident="$1";
  local version_ident_index="";
  if [[ "$ident" == "M" ]]; then
    version_ident_index=0;
  elif [[ "$ident" == "m" ]]; then
    version_ident_index=1;
  elif [[ "$ident" == "p" ]]; then
    version_ident_index=2;
  else
    logE "Argument for option '--bump-version' must be one of ('M', 'm', 'p')";
    exit 1;
  fi
  read_version;
  update_version "$version_ident_index" "$VERSION_EXTENSION";
  logI "Bumping current version ${VERSION}";
  write_version "development";
  logI "The new version is ${NEW_VERSION}";
  commit_version_change "Bump version to ${NEW_VERSION}";
}

CURRENT_BRANCH="$(git branch --show-current)";

if [[ $ARG_BUMP_VERSION == true ]]; then
  bump_version "$arg_opt_arg";
  exit 0;
fi

if [[ $ARG_CANCEL == true ]]; then
  cancel_release;
  exit 0;
fi

if [[ "$CURRENT_BRANCH" == "master" ]]; then
  commit_release_candidate;
elif [[ "$CURRENT_BRANCH" == "$STAGING_BRANCH" ]]; then
  commit_release;
else
  logW "Can only operate from within the 'master' or '${STAGING_BRANCH}' branch. Abort.";
  exit 1;
fi

exit 0;

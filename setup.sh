#!/bin/bash
# Setup script for the Fathom project.
# This script will create and initialize a virtual environment
# for the project and set up the python path for you.

function __b_in_subshell() {
  if [[ "${BASH_SOURCE[0]}" != "${0}" ]]; then
    echo "0";
  else
    echo "1";
  fi
}

function __b_confirm_setup() {
  local answer="";
  logI "The virtual environment for this project is not set up.";
  logI "Would you like to create the '${_VIRTENV_NAME}' virtual environment";
  logI "and install all needed dependencies? (y/N)";
  read -p "[INPUT] " answer;
  # Validate answer
  if [ -z "$answer" ]; then
    return 1;
  fi
  case "$answer" in
    1|YES|yes|Yes|Y|y|true|True)
    return 0;
    ;;
    0|NO|no|No|N|n|false|False)
    return 1;
    ;;
    *)
    logE "Invalid input";
    return 1;
    ;;
  esac
}

function __install_py_dependencies() {
  local requirements_file="requirements.txt";
  if [ -r "$requirements_file" ]; then
    logI "Installing Python dependencies";
    if ! ${_PIP_EXEC} install -r "${requirements_file}"; then
      logE "Failed to install Python dependencies";
      # Exit and remove virtual environment
      deactivate && rmvirtualenv "${_VIRTENV_NAME}";
      return 1;
    fi
  fi
  return 0;
}

function setup_virtual_env() {
  # Check for prerequisites
  local virtualenvwrapper_script="";
  if which virtualenvwrapper.sh &> /dev/null; then
    virtualenvwrapper_script="$(which virtualenvwrapper.sh)";
  fi
  if [ -z "$virtualenvwrapper_script" ]; then
    if [ -n "$VIRTUALENVWRAPPER_SCRIPT" ] && [ -r "$VIRTUALENVWRAPPER_SCRIPT" ]; then
      virtualenvwrapper_script="$VIRTUALENVWRAPPER_SCRIPT";
    else
      logE "Could not find the virtualenvwrapper utility.";
      logE "The ${BASH_SOURCE} script requires that the virtualenvwrapper shell functions" \
           "are available.";
      logE "Please see the following documentation on how to install virtualenvwrapper:";
      logE "https://virtualenvwrapper.readthedocs.io/en/latest/install.html";
      return 1;
    fi
  fi

  # Make sure the shell functions from the wrapper are available
  source "$virtualenvwrapper_script";

  # Ensure the required executables can be found
  if ! command -v "${_PYTHON_EXEC}" &> /dev/null; then
    logE "Could not find Python executable '${_PYTHON_EXEC}'";
    return 1;
  fi

  if ! command -v "${_PIP_EXEC}" &> /dev/null; then
    logE "Could not find PIP executable '${_PIP_EXEC}'";
    return 1;
  fi

  # Ensure that global vars are set
  if [ -z "${_VIRTENV_NAME}" ]; then
    logE "Virtual environment name not set." \
         "Please set variable '_VIRTENV_NAME' in .global.sh file";
    return 1;
  fi

  # Check if virtual environment is already active
  if [ -n "$VIRTUAL_ENV" ]; then
    # Check if the active env is the target env
    if [[ "$(basename "$VIRTUAL_ENV")" == "${_VIRTENV_NAME}" ]]; then
      # Environment is already active
      return 0;
    fi
    # A different environment is already active
    logW "A virtual environment is already active: '$VIRTUAL_ENV'";
    logW "Exit active virtual environment and try again";
    return 1;
  fi

  # Check if a virtual environment with the same name already exists
  if [ -n "$(lsvirtualenv -b |grep -x ${_VIRTENV_NAME})" ]; then
    # Environment is already set up, so we simply switch to it
    if ! workon "${_VIRTENV_NAME}"; then
      logE "Failed to switch to virtual environment '${_VIRTENV_NAME}'";
      return 1;
    fi
    # Successfully switched to environment
    return 0;
  fi

  if ! __b_confirm_setup; then
    logI "Abort";
    return 1;
  fi

  # Create the virtual environment
  logI "Creating virtual environment '${_VIRTENV_NAME}'"
  if ! mkvirtualenv "${_VIRTENV_NAME}"; then
    logE "Failed to create virtual environment.";
    logE "Function mkvirtualenv() returned non-zero exit status";
    return 1;
  fi

  # Ensure the created virtual environment is active
  if [ -z "$VIRTUAL_ENV" ]; then
    if ! workon "${_VIRTENV_NAME}"; then
      logE "Failed to switch to virtual environment '${_VIRTENV_NAME}'";
      # Remove virtual environment
      rmvirtualenv "${_VIRTENV_NAME}";
      return 1;
    fi
  fi

  if ! __install_py_dependencies; then
    return 1;
  fi

  # Add values from pythonpath file
  if [ -r ".pythonpath" ]; then
    local pypath="";
    while read -r line; do
      # Ignore comments
      if [[ ! "$line" == \#* ]]; then
        # Substitude variables
        pypath=$(echo "$line" |envsubst);
        logI "Adding '$pypath' to python path";
        if ! add2virtualenv "$pypath"; then
          logE "Failed to modify python path.";
          logE "Function add2virtualenv() returned non-zero exit status";
          # Exit and remove virtual environment
          deactivate && rmvirtualenv "${_VIRTENV_NAME}";
          return 1;
        fi
      fi
    done < ".pythonpath";
  fi
  logI "Setup completed";
  return 0;
}

function setup_dev_env() {
  local devenv_dir="build/devel";
  if [ -e "$devenv_dir" ]; then
    logE "Development environment already exists at '${devenv_dir}'";
    logE "Remove that directory if you want to create a new environment";
    return 1;
  fi
  logI "Setting up the local development environment...";

  local org_name="TestOrg";
  local org_secret="secret";
  local sys_passwd="fathom";
  local admin_user_id="alpha";
  local admin_user_name="Administrator";
  local admin_passwd="alpha";
  local project_id="test-project-1";
  local project_name="Test Project 1";
  local project_description="A Local Test Project";
  printf "${org_name}
${sys_passwd}
${sys_passwd}
${admin_user_id}
${admin_user_name}
${admin_passwd}
${admin_passwd}
${org_secret}\n" | bash test.sh --interactive server setup > /dev/null;
  if (( $? != 0 )); then
    logE "Failed to run server setup procedure";
    return 1;
  fi
  if ! bash test.sh --interactive fathom setup config user > /dev/null; then
    logE "Failed to run user configuration setup procedure";
    return 1;
  fi
  if ! mkdir -p "${devenv_dir}/projects/${project_id}"; then
    logE "Failed to create project test fixture directory";
    return 1;
  fi
  if ! cp -R "tests/fixtures/res/projects/${project_id}" \
             "${devenv_dir}/projects/${project_id}/site"; then
    logE "Failed to copy project resource test fixture files";
    return 1;
  fi

  local project_config="[Project]

id=${project_id}

name=${project_name}

description=${project_description}

version=1.0.0

assets=site

[Server]

name=Local Development Server
"
  echo "$project_config" > "build/devel/projects/${project_id}/fathom.cfg";

  local server_pid="";
  ${_PYTHON_EXEC} -m raven.fathom.server serve &> /dev/null &
  server_pid=$!;
  sleep 2; # Give server time to start
  if ! kill -0 "${server_pid}" 2> /dev/null; then
    wait "${server_pid}" 2> /dev/null;
    logE "Failed to start the Fathom server";
    return 1;
  fi

  if ! bash test.sh --interactive client \
      manage project create ${project_id} \
      --name "${project_name}" \
      --description "${project_description}" > /dev/null; then
    kill -TERM "${server_pid}" 2> /dev/null;
    wait "${server_pid}" 2> /dev/null;
    logE "Failed to set up project";
    return 1;
  fi
  if ! bash test.sh --interactive client \
      manage user assign ${admin_user_id} ${project_id} > /dev/null; then
    kill -TERM "${server_pid}" 2> /dev/null;
    wait "${server_pid}" 2> /dev/null;
    logE "Failed to assign user to project";
    return 1;
  fi
  kill -TERM "${server_pid}" 2> /dev/null;
  wait "${server_pid}" 2> /dev/null;
  local example_cmd="deploy --project-directory build/devel/projects/${project_id}";
  logI "Development environment setup completed.";
  logI "";
  logI "${devenv_dir}/${_CYAN}server${_NC}   -> contains the server working directory.";
  logI "${devenv_dir}/${_CYAN}user${_NC}     -> contains the user home directory.";
  logI "${devenv_dir}/${_CYAN}projects${_NC} -> contains the user project workspace directory.";
  logI "";
  logI "The server's system user password is: ${_CYAN}${sys_passwd}${_NC}";
  logI "The shared secret of organisation ${_CYAN}${org_name}${_NC} is: ${_CYAN}${org_secret}${_NC}";
  logI "The admin user ${_CYAN}${admin_user_id}${_NC} has password ${_CYAN}${admin_passwd}${_NC}";
  logI "The admin user ${_CYAN}${admin_user_id}${_NC} is assigned to project ${_CYAN}${project_id}${_NC}";
  logI "";
  logI "You can now use interactive testing with this environment.";
  logI "Start the server with:";
  logI "  ./test.sh --interactive server";
  logI "Then, for example, deploy resources:";
  logI "  ./test.sh --interactive client ${example_cmd}";
  logI "";
  return 0;
}

# Source configurations
if ! source ".global.sh"; then
  echo "ERROR: Failed to source globals.";
  echo "Are you in the project root directory?";
  exit 1;
fi

# Determine whether this script is sourced or executed in a subshell
if [[ $(__b_in_subshell) == "1" ]]; then
  logE "Please run this script by sourcing it";
  exit 1;
fi

# Automatically activate the virtual env unless this
# behaviour is suppressed by specifying the env var
if [[ "$SETUPSH_VIRTUALENV_AUTO_ACTIVATE" != "0" ]]; then
  setup_virtual_env;
fi

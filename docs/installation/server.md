# Server Installation

The Fathom server can be installed in two separate ways. For Debian-based
systems we provide a Debian package that handles the integration of the
server application into the system. Alternatively, you can also manage the
Fathom server installation manually.

## Debian Server Package

Fathom provides a `fathom-server` Debian meta-package for server
installations on Debian-based systems. The package reuses the host
`/usr/bin/python3` interpreter and installs bundled Fathom base/server wheels
plus their Python dependencies into a private virtual environment. It does not
install into or modify the host system Python.

### Requirements

- Debian-based Linux distribution
- Python 3.11 or newer
- `python3-venv`
- Access to PyPI, or to a compatible private mirror, during package
  configuration and upgrade
- CA/proxy configuration when required by the environment

The package pins Fathom's direct third-party dependencies exactly. Pip resolves
their transitive dependencies for the target host's Python version,
architecture, and environment markers.

### Package layout

| Path | Purpose |
| --- | --- |
| `/usr/bin/fathom-server` | Stable command wrapper |
| `/usr/lib/fathom-server/releases/` | Versioned private virtual environments |
| `/usr/lib/fathom-server/current` | Active virtual-environment symlink |
| `/usr/share/fathom-server/wheels/` | Exact bundled Fathom base/server wheels |
| `/usr/share/fathom-server/python-dependencies.txt` | Pinned direct third-party constraints |
| `/etc/fathom-server/fathom.cfg` | Server configuration conffile |
| `/etc/fathom-server/environment` | Runtime environment overrides |
| `/var/lib/fathom-server/` | Application working directory |

The current application version is read from the installed
`raven-fathom-server` distribution metadata inside the active venv.
`/var/lib/fathom-server/VERSION` has a different purpose: it records the version
of the last normal server startup for migration detection. The server creates
or updates that file through its post-installation/update procedures; the
Debian package must not ship or overwrite it.

The package creates a non-login `fathom` service account. Package upgrades
create and validate a new venv before switching the active symlink. The
previous venv is retained for service rollback.

### Build

Build the Fathom Python distributions before the Debian package.

From the repository root:

```shell
./build.sh --native-package
```

The package is placed directly under `build/dist/`.

### Install

Configure a proxy, private index, or custom CA in
`/etc/fathom-server/environment` before upgrading an existing installation.
For a first installation, environment variables exported to apt/dpkg are also
honored by pip.

```shell
sudo apt install ./fathom-server_<version>_all.deb
```

### Initial setup

The package does not prompt for any application settings from `postinst`, and
it does not start an unconfigured service. Review the conffile, then run setup
as the `fathom` service account:

```shell
sudo -u fathom /usr/bin/fathom-server setup
```

The interactive setup procedure prompts for the following items in order:

1. **Organisation name** — the name displayed in the server info endpoint.
2. **System user password** — the password for the local `fathom` system
   account used exclusively for maintenance operations (password resets, secret rotation).
   This account is never accessible over the network. Store
   the password securely. If it is lost, the credential must be corrected
   directly in the SQLite database.
3. **Initial administrator username and password** — the first account that
   can log in and manage users and projects via the client CLI.
4. **Shared signup secret** — a secret token that must be supplied by newly
   created users during the sign-up procedure. Press enter to auto-generate
   one. Store it securely.

Once setup is complete, enable and start the service:

```shell
sudo systemctl enable --now fathom-server.service
sudo systemctl status fathom-server.service
```

The service unit runs as the `fathom` account with a restricted filesystem.
If `deployment.site.directory` is changed to a path outside
`/var/lib/fathom-server`, add an equivalent systemd drop-in `ReadWritePaths`
setting before starting the service.

Committed deployment content is served at the HTTP URL path configured by
`deployment.site.path` (by default, `/site`) when
`deployment.site.serving.enabled` is set to `true`. Serving is disabled by
default. For example, a file deployed as `project/1.0.0/index.html` is available below
`http://<host>:8080/site/project/1.0.0/index.html`.

### Local administration

All user and project management is performed through the client CLI.
The `fathom-server` command provides two additional local-only operations that
authenticate against the system user password set during setup. These commands
must be run as the `fathom` service account:

#### Reset a user's credentials

Places the target user in RESET state. The user cannot log in until they
complete the sign-up procedure again using the current shared secret.

```shell
sudo -u fathom /usr/bin/fathom-server reset user <IDENTIFIER>
```

#### Rotate the shared signup secret

Replaces the shared secret used during the sign-up procedure. Existing active
users are unaffected. Users currently in ONBOARDING or RESET state have been
stamped with the previous secret. They will need their credentials reset again
to receive the updated secret.

```shell
sudo -u fathom /usr/bin/fathom-server reset shared-secret
```

Both commands prompt for the system user password before executing.

### Upgrade and rollback

An upgrade installs a complete new venv in
`/usr/lib/fathom-server/releases/` and keeps the previous release target. If
pip, entry-point validation, or service restart fails, the
active symlink is switched back to the old venv.

Transitive dependency security fixes can become available through PyPI while
the direct versions remain pinned. Because this changes the effective
environment without changing the direct constraints, installations are
reproducible at the direct-dependency level rather than as a fully immutable
transitive graph. If that stronger guarantee is required, use validated
per-runtime locks in a separate package policy.

### Remove and purge

`apt remove fathom-server` stops the service and removes the generated venv but
preserves `/var/lib/fathom-server` and `/etc/fathom-server`.

`apt purge fathom-server` explicitly removes the package state, including the
SQLite database and deployed documentation. Back up
`/var/lib/fathom-server` before purging a production installation.


## Manual Installation

The Fathom server is an executable Python application that provides
the `fathom-server` command as a console script entrypoint. As such, you may
install the server manually via *pip* or *pipx*. We recommend using
*pipx* for isolation.

```shell
pipx install raven-fathom-server
```

This will install the server in an isolated environment managed by *pipx*
and provide the `fathom-server` command.

In a manual installation, you will need to manage the service, environment and
server working directory yourself.


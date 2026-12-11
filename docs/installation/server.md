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
install into or modify the host system Python environment.

### Initial setup

Install the provided package with:

```shell
sudo apt install fathom-server_<version>_<arch>.deb
```

This will install but not automatically start the service. After installation
the service is still unconfigured. Review the server configuration file, then
run setup as the `fathom` service account:

```shell
sudo -u fathom fathom-server setup
```

The interactive setup procedure prompts for some information to initialize
the service.

Once setup is complete, enable and start the service:

```shell
sudo systemctl enable --now fathom-server.service
sudo systemctl status fathom-server.service
```

### Package Installation Layout

| Path | Description |
| --- | --- |
| `/usr/bin/fathom-server` | Command executable |
| `/usr/lib/fathom-server/v/` | Versioned private virtual environments |
| `/usr/lib/fathom-server/current` | Active virtual-environment symlink |
| `/usr/share/fathom-server/wheels/` | Exact bundled Fathom base/server wheels |
| `/usr/share/fathom-server/python-dependencies.txt` | Pinned direct third-party dependencies |
| `/etc/fathom-server/fathom.cfg` | Server configuration file |
| `/etc/fathom-server/environment` | Runtime environment overrides |
| `/var/lib/fathom-server/` | Application working directory |

The package creates a non-login `fathom` service account.

### Using a Reverse Proxy

The service unit runs as the `fathom` account with a restricted filesystem.
If `deployment.site.directory` is changed to a path outside
`/var/lib/fathom-server`, add an equivalent *systemd* drop-in `ReadWritePaths`
setting before starting the service.

For example, to store committed deployments in `/srv/docs`, first
create a directory that the `fathom` account owns and all users can read and
traverse:

```shell
sudo install -d -o fathom -g fathom -m 0755 /srv/docs
```

The server retains write access through its ownership of the directory, while
the reverse proxy only needs read and directory-traversal access. Deployed
directories and files are set to `0755` and `0644`, respectively.

Set the absolute path in `/etc/fathom-server/fathom.cfg`:

```ini
deployment.site.directory=/srv/docs
```

Then create a systemd override for the service:

```shell
sudo systemctl edit fathom-server.service
```

Add the following content to the editor:

```ini
[Service]
ReadWritePaths=/srv/docs
```

Save and close the editor, then reload systemd and start or restart the
service:

```shell
sudo systemctl restart fathom-server.service
```

`ReadWritePaths` entries in the drop-in are added to the package's existing
entry for `/var/lib/fathom-server`, they do not replace it.

### Local Administration

All user and project management is performed through the client CLI.
The `fathom-server` command provides two additional local-only operations that
authenticate against the system user password set during setup. These commands
must be run as the `fathom` service account.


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


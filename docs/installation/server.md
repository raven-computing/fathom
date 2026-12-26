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

Download a Debian-package for the Fathom server from the [Release Page](https://github.com/raven-computing/fathom/releases) and install it with:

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

### Serving Deployed Documentation with a Web Server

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
the web server only needs read and directory-traversal access. Deployed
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
Packages are available on [PyPI](https://pypi.org/project/raven-fathom-server).

In a manual installation, you will need to manage the service, environment and
server working directory yourself.

## Using a Reverse Proxy

When exposing the Fathom server to the public web, we recommend to run a reverse proxy
in front of it and make the Fathom server listen only on the loopback
interface. This documentation assumes you are using Apache2 as the reverse proxy.

First, we recommend that you restrict the server to listen only on the loopback interface.
In `/etc/fathom-server/fathom.cfg`, or the equivalent configuration file for a
manual installation, use:

```ini
[Server]
address.listen=127.0.0.1
port.listen=8080
reverse_proxy.enabled=true
```

The `reverse_proxy.enabled` setting makes Fathom trust the
`X-Forwarded-For`, `X-Forwarded-Host`, and `X-Forwarded-Proto` headers provided
by the proxy. It is disabled by default. Enable it only when the Fathom server
cannot be reached directly by untrusted clients, as otherwise a client could
forge its logged address with a request header.

Restart the Fathom service after changing its configuration.

Enable the Apache proxy modules:

```shell
sudo a2enmod proxy proxy_http
```

Add the following directives to the Apache2 virtual host that serves your public site:

```apache
ProxyRequests Off
ProxyPreserveHost On

ProxyPass        "/fathom/somesecretpath/" "http://127.0.0.1:8080/" retry=0
ProxyPassReverse "/fathom/somesecretpath/" "http://127.0.0.1:8080/"
```

`ProxyRequests Off` prevents Apache from operating as an open forward proxy,
while `ProxyPreserveHost On` forwards the original host header to Fathom. Keep
the trailing slashes in both `ProxyPass` arguments. They ensure that the public
path prefix is removed when a request is forwarded to the backend.

Apache's `mod_proxy` automatically supplies `X-Forwarded-For`. The access log
written by Fathom will then contain the original client address. If a different
reverse proxy is used, configure it to set the `X-Forwarded-For` header.

Replace `somesecretpath` with a long, randomly generated, unguessable path
known only to administrators and Fathom clients. Configure clients with the
complete public prefix:

```ini
[Server-1]
name=Production
domain=fathom.example.com
port=443
location=/fathom/somesecretpath
transport.secure=true
```

The configured `location` must match the proxy path.

After saving the virtual host configuration, validate and reload Apache:

```shell
sudo apache2ctl configtest
sudo systemctl reload apache2
```

Using a secret path does not replace authentication or TLS. It merely adds an additional
layer of protection by reducing the public attack surface because a client cannot reach
the Fathom server unless it knows the exact path, and an attacker must first discover
that path before attempting an attack against Fathom. Use HTTPS for the public Apache
virtual host and keep the loopback-only listener inaccessible from other network
interfaces.

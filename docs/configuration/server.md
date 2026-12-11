# Server Configuration

The Fathom server reads its application settings from an INI-style
configuration file. All server settings belong to the `[Server]` section.

The server looks for the following file names in its working directory, in
this order:

1. `fathom.cfg`
2. `fathom.config`
3. `app.cfg`
4. `app.config`

You can select a file outside the working directory explicitly. The path must
be absolute:

```shell
fathom-server --config-file /etc/fathom/fathom.cfg serve
```

To create `fathom.cfg` with the default values when no configuration file
exists, start the server with:

```shell
fathom-server --create-default-config serve
```

If no configuration file is found, the server uses the defaults shown below.

## Example

```ini
[Server]
debug.mode.enabled=false

deployment.staging.directory=staging
deployment.site.directory=site
deployment.site.serving.enabled=false
deployment.site.serving.path=/site

address.listen=0.0.0.0
port.listen=8080
port.check.bind=true
thread_pool.size=10

compression.gzip.enabled=false
request_header.size.max=2MB
request_body.size.max=200MB
```

## General Settings

- `debug.mode.enabled`: Enables server debug behaviour.
  Debug mode is not suitable for a production environment. The default is `false`.

## Deployment Directories

- `deployment.staging.directory`: Directory used as the temporary staging area while deployments are processed. The default is `staging`.
- `deployment.site.directory`: Directory containing the committed deployment files. The default is `site`.

Relative paths are resolved from the Fathom server working directory. Absolute paths may also be used.

## Static Site Serving

- `deployment.site.serving.enabled`: Serves the committed deployment site over HTTP. The default is `false`.
- `deployment.site.serving.path`: URL path at which the deployment site is mounted. The default is `/site`.

Committed deployment content is served at the HTTP URL path configured by
`deployment.site.serving.path` when `deployment.site.serving.enabled` is set to
`true`.
Serving is disabled by default. For example, a file deployed
as `project/1.0.0/index.html` is available
at `http://<host>:<port>/site/project/1.0.0/index.html`.

For example, assuming the Fathom server is configured to be accessible over `example.com`, then these settings make files from the deployment directory available below `example.com/docs`:

```ini
[Server]
deployment.site.serving.enabled=true
deployment.site.serving.path=/docs
```

This option is disabled by default. It is recommended to use a dedicated reverse proxy or web server to serve the deployed documentation instead.

## Network and Request Handling

- `address.listen`: Hostname or IP address on which the server listens. The default (`0.0.0.0`) accepts connections on every IPv4 network interface.
- `port.listen`: TCP port on which the server listens. The default is `8080`.
- `port.check.bind`: Checks whether the configured port can be bound before the server starts. The default is `true`.
- `thread_pool.size`: Number of worker threads used to handle incoming requests. The default is `10`.
- `compression.gzip.enabled`: Enables GZIP compression for response bodies. The default is `false`.
- `request_header.size.max`: Maximum accepted request header size. The default is `2MB`.
- `request_body.size.max`: Maximum accepted request body size. The default is `200MB`.

Size values support the unit forms, such as `B`, `KB`, `MB`, and `GB`.

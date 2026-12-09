# Client Configuration

The main configuration file for the client is about specifying user-specific settings and configuring servers that the client can connect to. All of this is stored in an INI-style `user.cfg` file under the system user's home directory in the file `~/.config/fathom/user.cfg`.

After installation, you can tell the Fathom client application to create a stub user configuration file. In a terminal, run the command:

```shell
fathom setup config user
```

Afterwards you can edit the generated `user.cfg` configuration file.

The user configuration file looks like this:

```ini
[User]
logging.enabled=true

[Server-1]
name=Production
domain=fathom.example.com
username=myuser
password=mypassword
port=443
location=/api
transport.secure=true

[Server-2]
name=Development
domain=fathom-devel.example.com
username=myuser
```

### User Section

These settings apply to the system user that invokes the client.

- `logging.enabled`: Enable logging to a user-specific file (default: `false`)

### Server Section (repeatable)

You can define multiple servers for different environments:

- `name`: Server identifier. Can be used to reference this server from a project configuration.
- `domain`: Server domain or IP address.
- `username`: Username for this server (leave empty to be prompted interactively).
- `password`: Password for this server (leave empty to be prompted interactively).
- `port`: Server port to connect to.
- `location`: Path location on the server (e.g. `/fathom`).
- `transport.secure`: Use a secure network connection (default: `true`).

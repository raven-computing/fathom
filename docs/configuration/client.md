## User Configuration

The user configuration file `~/.config/fathom/config/user.cfg` is used to store personal settings:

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

**[User] Section:**

- `logging.enabled`: Enable logging to a user-specific file (default: `false`)
- `username`: Default username for authentication
- `password`: Default password (leave empty to be prompted interactively)

**[Server] Section (repeatable):**

Define multiple servers for different environments:

- `name`: Server identifier (used to reference this server)
- `domain`: Server domain or IP address
- `username`: Username for this server
- `password`: Password for this server (leave empty to be prompted interactively)
- `port`: Server port
- `location`: Path location on the server (e.g., `/api`)
- `transport.secure`: Use a secure network connection (default: `true`)

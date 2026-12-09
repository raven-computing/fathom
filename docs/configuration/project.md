# Project

## Project Configuration

The `fathom.cfg` file defines your project and deployment settings. It must be placed in your project root directory or under a `docs` subdirectory.

The file format is a classic `.ini` style format. The project configuration file is intended to be checked in to source control.

You can tell the Fathom client application to create a project configuration file with default values for you. In a terminal, change your working directory to the source root directory of your project and run the command:

```shell
fathom setup config project
```

Afterwards you can edit the generated `fathom.cfg` configuration file and add your specific project details and perhaps remove unsued parts.

#### Project Section

The `[Project]` section contains essential project information:

```ini
[Project]
id=unique-project-id
name=Project Display Name
description=Brief description of the project
version=1.0.0
domain=docs.example.com
assets=build/html
```

**Configuration Keys:**

- `id` (required): Unique identifier for your project
- `name` (optional): Human-readable project name
- `description` (optional): Your short project slogan
- `version` (required): Version string for the documentation
- `domain` (optional): Domain where documentation will be accessible
- `assets` (required): Path to the directory containing built documentation files (relative or absolute)

At a minimum you have to specify the project's ID, the current version and where the built documentation assets can be found.

#### Server Section

It is recommended to also specify the Fathom server to be used in the context of a specific project. This is helpful because usually each project is handled by exactly one server, and in case you have multiple servers, it becomes unambiguous which one to use.

You can specify the complete details of a Fathom server location in the `Server` section of the project configuration, however, we recommend that you only specify the `name` of the server and refer to the remaining details in your user configuration:

```ini
[Server]
name=MyServer

```

That way you can manage the connection details of a server in only one file.

**Configuration Keys:**

- `name` (required): The name of the server. May refer to a name defined in the user configuration file.
- `domain` (optional): The DNS domain or IP address of the server.
- `username` (optional): The username to use for authentication. Leave unspecified to be prompted interactively
- `password` (optional): The password to use for authentication. Leave unspecified to be prompted interactively
- `port` (optional): The port to connect to.
- `location` (optional): The path location of the server under the given domain.
- `transport.secure` (optional): Whether to use secure networking protocols (default is true)

#### File Filters

File filters allow you to include or exclude specific files from your deployment.

##### Include Filter

Include only files matching specific criteria:

```ini
[Filter-Include]
file.type=any
file.names=["index.html", "404.html"]
file.extensions=[".html", ".css", ".js"]
file.prefixes=["search", "api"]
file.size.min=1
file.size.max=10MB
file.ignore.nonexistent=false
```

##### Exclude Filter

Exclude files matching specific criteria:

```ini
[Filter-Exclude]
file.type=any
file.names=["draft.html", "internal.html"]
file.extensions=[".tmp", ".bak"]
file.prefixes=["_draft"]
```

**Filter Options:**

- `file.type`: Type of files to match (`any`, `file`, `directory`)
- `file.names`: List of exact file names to match
- `file.extensions`: List of file extensions to match (include the dot)
- `file.prefixes`: List of filename prefixes to match
- `file.size.min`: Minimum file size (supports units: B, KB, MB, GB)
- `file.size.max`: Maximum file size
- `file.ignore.nonexistent`: Whether to ignore files that don't exist (default: `false`)

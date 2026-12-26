# Client Installation

The client package provides both the `fathom` command-line tool as well as the Python library API inside the `raven.fathom.client` namespace.

## Application

Install the Fathom client with *pipx*:

```shell
pipx install raven-fathom-client
```

Packages are available on [PyPI](https://pypi.org/project/raven-fathom-client).

## Library

Add the client library to your project dependencies:

```
raven-fathom-client
```

In your Python code, you can then access the API by importing symbols from the `raven.fathom.client` package:

```python
from raven.fathom.client import *
```

See the [API Reference](../api.md) for more information.

## User-Wide Installation

Since the Fathom client has no third-party dependencies, you may also safely install it directly via *pip* into your system user's global site-packages:

```shell
pip install --user raven-fathom-client
```
Again, since the Fathom client has no third-party runtime dependencies, this is generally safe. However, unless you really want the CLI and/or API to be available globally, we generally still recommend to install via *pipx* as it handles PATH management and isolation via virtual environments for you automatically.


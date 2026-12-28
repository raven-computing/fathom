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

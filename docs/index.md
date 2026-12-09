# Fathom

## Introduction

Fathom is a tool for automatically deploying built documentation resources of
your software projects to a central location. It provides a simple way to
publish and maintain documentation across multiple projects, making it easy
to keep your documentation accessible and up-to-date.

The Fathom project consists of three main components:

- **Client**: A Python command-line application that packages and deploys
documentation. Also provides an API for programmatic interaction.
- **Server**: A web server application that receives and deploys documentation
resources to the appropriate location.
- **Base Package**: Common code shared between client and server.

Fathom simplifies the documentation release workflow by:

- **Automating deployment**: Package and deploy with a single command
- **Centralizing documentation**: Deploy multiple projects to a single
documentation server
- **Integrating with CI/CD**: Deploy from your build server or GitHub Actions
- **Filtering content**: Selectively include or exclude files based on patterns
- **Version management**: Track documentation versions alongside your
project releases
- **User management**: Support for dedicated user authentication to
control access

## Requirements

- Python 3.11 or higher

## Usage

### Basic Deployment

Deploy documentation using command-line options:

```bash
fathom deploy
```

You'll be prompted for your password if you didn't specify the `password` in the configuration file, and then Fathom will package and deploy your documentation resources.

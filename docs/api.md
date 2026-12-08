# API Reference

This is the API documentation for the Fathom client library. Only the Fathom client provides an API that consumers can use to programmatically steer the client. The Fathom server does not offer an API.

Use the Fathom client API when you need programmatic control over deployments or want to integrate Fathom into your own Python applications.

!!! info "Important"
    Only symbols that can be imported by consumers through the `raven.fathom.client` package are part of the API. DO NOT import symbols from specific modules directly. This is not supported by the API contract and may break between versions.

## Overview

### Package `raven.fathom.client`

### Constants

* [ENVIRONMENT_VARIABLE_USER_NAME](#raven.fathom.client.authentication.ENVIRONMENT_VARIABLE_USER_NAME)
* [ENVIRONMENT_VARIABLE_USER_PASSWORD](#raven.fathom.client.authentication.ENVIRONMENT_VARIABLE_USER_PASSWORD)
* [FATHOM_CLIENT_LOGGER_NAME](#raven.fathom.client.logging.FATHOM_CLIENT_LOGGER_NAME)
* [UNBOUND_FILE_SIZE](#raven.fathom.client.filter.UNBOUND_FILE_SIZE)

### Classes

* [ClientAuthentication](#raven.fathom.client.authentication.ClientAuthentication)
* [DeploymentResult](#raven.fathom.client.deployment.DeploymentResult)
* [DocsDir](#raven.fathom.client.documentation.DocsDir)
* [DocsFile](#raven.fathom.client.documentation.DocsFile)
* [DocumentationResource](#raven.fathom.client.documentation.DocumentationResource)
* [FathomDeployment](#raven.fathom.client.deployment.FathomDeployment)
* [Project](#raven.fathom.client.project.Project)
* [ServerLocator](#raven.fathom.client.locator.ServerLocator)

### Functions

None

### Exceptions

* [DeploymentException](#raven.fathom.client.deployment.DeploymentException)
* [FathomClientException](#raven.fathom.client.exceptions.FathomClientException)
* [InvalidConfigurationException](#raven.fathom.client.exceptions.InvalidConfigurationException)


## Quick Example

### Basic Deployment Flow

The following is a complete example of how you can use the client API to execute a deployment.

```python
from raven.fathom.client import DocumentationResource, DocsDir
from raven.fathom.client import Project
from raven.fathom.client import FathomDeployment, DeploymentResult
from raven.fathom.client import DeploymentException
from raven.fathom.client import ServerLocator
from raven.fathom.client import ClientAuthentication

# 1. Define documentation resources
docs = DocumentationResource()
docs += DocsDir("build/html")

# 2. Configure server location
locator = ServerLocator("fathom.example.com")
locator.secure_connection = True

# 3. Create deployment
deployment = FathomDeployment(locator)
deployment.set_project(Project(identifier="myproject"))
deployment.use_authentication(ClientAuthentication("username", "password"))
deployment.add_resource(docs)

# 4. Deploy
try:
    result: DeploymentResult = deployment.deploy()
except DeploymentException as ex:
    print("An exceptional error has occurred!")
    print(ex)
else:
    if result.is_successful():
        print("Deployment successful")
    else:
        print("Deployment failed:")
        print(result.info_message)
```

## Project Management

Definitions of types to manage projects for which documentation resources can be deployed.

::: raven.fathom.client.project.Project

## Documentation Resources

Definitions of types to build documentation resource structures. This is used to defined what files should get deployed.

::: raven.fathom.client.documentation.DocsFile

::: raven.fathom.client.documentation.DocsDir

::: raven.fathom.client.documentation.DocumentationResource

## File Filtering

Definitions of types to allow files within documentation resource structures to be filtered according to various criteria.

::: raven.fathom.client.filter.FileFilter

::: raven.fathom.client.filter.FileSizeRange

::: raven.fathom.client.filter.UNBOUND_FILE_SIZE
    handler: python
    options:
      show_root_heading: true
      show_symbol_type_heading: false
      show_root_full_path: false
      show_attribute_values: false

## Deployment

Definitions of types to handle and execute resource deployments.

::: raven.fathom.client.deployment.FathomDeployment

::: raven.fathom.client.deployment.DeploymentResult

::: raven.fathom.client.deployment.DeploymentException

## Server Location

Definitions of types to locate a Fathom server.

::: raven.fathom.client.locator.ServerLocator

## Authentication

Definitions of types used by the client to authenticate itself when communicating with a Fathom server.

::: raven.fathom.client.authentication.ENVIRONMENT_VARIABLE_USER_NAME
    handler: python
    options:
      show_root_heading: true
      show_symbol_type_heading: true
      show_root_full_path: false
      show_attribute_values: false

::: raven.fathom.client.authentication.ENVIRONMENT_VARIABLE_USER_PASSWORD
    handler: python
    options:
      show_root_heading: true
      show_symbol_type_heading: true
      show_root_full_path: false
      show_attribute_values: false

[](){ #raven.fathom.client.authentication.ClientAuthentication }
::: raven.fathom.base.authentication.ClientAuthentication
    handler: python
    options:
      show_root_heading: true
      show_symbol_type_heading: false
      show_root_full_path: false
      show_attribute_values: false

## Logging

::: raven.fathom.client.logging.FATHOM_CLIENT_LOGGER_NAME
    handler: python
    options:
      show_root_heading: true
      show_symbol_type_heading: true
      show_root_full_path: false
      show_attribute_values: false

## Exceptions

Type definitions of general exceptions.

::: raven.fathom.client.exceptions.FathomClientException

::: raven.fathom.client.exceptions.InvalidConfigurationException

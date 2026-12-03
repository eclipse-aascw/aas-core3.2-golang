<!--
SPDX-FileCopyrightText: 2026 aas-core3.2-golang AUTHORS

SPDX-License-Identifier: MIT
-->

# aas-core3.2-golang

[![CI](https://github.com/eclipse-aascw/aas-core3.2-golang/actions/workflows/ci.yml/badge.svg)](https://github.com/eclipse-aascw/aas-core3.2-golang/actions/workflows/ci.yml)
[![CI for development scripts](https://github.com/eclipse-aascw/aas-core3.2-golang/actions/workflows/ci-for-dev-scripts.yml/badge.svg)](https://github.com/eclipse-aascw/aas-core3.2-golang/actions/workflows/ci-for-dev-scripts.yml)
[![Reuse](https://github.com/eclipse-aascw/aas-core3.2-golang/actions/workflows/reuse.yml/badge.svg)](https://github.com/eclipse-aascw/aas-core3.2-golang/actions/workflows/reuse.yml)
[![Coverage Status](https://coveralls.io/repos/github/eclipse-aascw/aas-core3.2-golang/badge.svg?branch=main)](https://coveralls.io/github/eclipse-aascw/aas-core3.2-golang?branch=main)
[![Go Reference](https://pkg.go.dev/badge/github.com/eclipse-aascw/aas-core3.2-golang.svg)](https://pkg.go.dev/github.com/eclipse-aascw/aas-core3.2-golang)

A Go SDK for creating, validating, and serializing Asset Administration Shell (AAS) V3.2 models and API payloads. The SDK is generated from the [AAS V3.2 metamodel][aas-core-meta].

This SDK is part of [Eclipse AAS Core Works][eclipse-aas-core-works].

[Getting Started](#getting-started) · [API](#api) · [Design Decisions](#design-decisions) · [Contributing Guide](#contributing-guide) · [Change Log](#change-log)

## What's new in V3.2

- **Part 2 API payloads.** The SDK includes shell and submodel descriptors, endpoint and service descriptions, paginated results, metadata and ValueOnly views, operation requests and results, and queries. Use these types to read and write payloads in your AAS client or server.
- **Open JSON values.** Payloads such as ValueOnly results can carry nested objects and arrays through `types.JsonValue`, `types.JsonObject`, and `types.JsonArray`.
- **XML for JSON-valued fields.** The XML serializer and deserializer use a subset of XML-RPC to represent those values within AAS XML documents.

## Getting Started

### Install the SDK

Use Go 1.26 or later. Fetch the model types from your application's Go module.

```sh
go get github.com/eclipse-aascw/aas-core3.2-golang/types
```

Import other packages from the same module as needed.

### Create, Get and Set

Each model type has a constructor that takes its required properties. Use getters and setters for the remaining properties. Optional scalar values such as a property's `IDShort()` are pointers. A `nil` pointer means the property is absent.

#### Example of Creating an Environment with a Submodel

```go
package main

import (
	"fmt"

	"github.com/eclipse-aascw/aas-core3.2-golang/types"
)

func main() {
	temperature := types.NewProperty(types.DataTypeDefXSDDouble)
	idShort := "Temperature"
	value := "21.5"
	temperature.SetIDShort(&idShort)
	temperature.SetValue(&value)

	submodel := types.NewSubmodel("urn:example:submodel:measurements")
	submodel.SetSubmodelElements([]types.ISubmodelElement{temperature})

	env := types.NewEnvironment()
	env.SetSubmodels([]types.ISubmodel{submodel})

	fmt.Println(env.Submodels()[0].ID())
}
```

A `Property` stores its value as text. `DataTypeDefXSDDouble` specifies how to interpret and validate that text.

#### Getters with a Default Value

Some optional properties have a default specified by the metamodel. For example, `submodel.Kind()` returns `nil` when the kind is absent. `submodel.KindOrDefault()` returns `types.ModellingKindInstance` in that case.

### Switch on Runtime Types

Use `ModelType()` when working with an interface such as `types.ISubmodelElement`. After checking the model type, assert the corresponding interface to access its properties. The interface also works with instances wrapped by [enhancing](#enhancing).

```go
for _, element := range submodel.SubmodelElements() {
	switch element.ModelType() {
	case types.ModelTypeProperty:
		property := element.(types.IProperty)
		if value := property.Value(); value != nil {
			fmt.Println(*value)
		}
	}
}
```

### Iterate

Call `DescendOnce` for immediate children or `Descend` to walk the object tree recursively. The callback starts at the children. Return `true` to stop the traversal.

```go
env.Descend(func(instance types.IClass) bool {
	fmt.Println(instance.ModelType())
	return false
})
```

#### Iterate over Enumeration Literals

Use the generated `LiteralsOf…` arrays to list the supported values. Use [`stringification`][pkg-stringification] to obtain their wire names.

```go
for _, kind := range types.LiteralsOfModellingKind {
	fmt.Println(stringification.MustModellingKindToString(kind))
}
```

### Verify

Call [`verification.Verify`][pkg-verification] to check a model and its descendants. Each violation carries a message and a path. Return `false` from the callback to keep collecting violations, or `true` to stop at the first one.

```go
verification.Verify(env, func(err *verification.VerificationError) bool {
	fmt.Println(err)
	return false
})
```

#### Omitted Constraints

Some constraints require an AAS registry, reference resolution, or knowledge of the meaning of multilingual text. The [`types` package documentation][pkg-types] lists the omissions.

### JSON de/serialization

[`jsonization`][pkg-jsonization] converts SDK objects to and from Go values that can be used with `encoding/json`. Call `Verify` separately to check model constraints.

#### Serialize to JSON

```go
func encodeJSON(env types.IEnvironment) ([]byte, error) {
	doc, err := jsonization.ToJsonable(env)
	if err != nil {
		return nil, err
	}
	return json.MarshalIndent(doc, "", "  ")
}
```

#### De-serialize from JSON

```go
func decodeJSON(data []byte) (types.IEnvironment, error) {
	var doc interface{}
	if err := json.Unmarshal(data, &doc); err != nil {
		return nil, err
	}
	return jsonization.EnvironmentFromJsonable(doc)
}
```

Use the corresponding `FromJsonable` function for another top-level type, such as `SubmodelFromJsonable` or `GetSubmodelsValueResultFromJsonable`.

### XML de/serialization

[`xmlization`][pkg-xmlization] works with the standard library's `encoding/xml`. The namespace for AAS V3.2 is `https://admin-shell.io/aas/3/2`.

#### Serialize to XML

Pass `true` to `xmlization.Marshal` to write the AAS namespace on the root element. `Marshal` flushes the encoder before returning.

```go
func encodeXML(env types.IEnvironment) ([]byte, error) {
	var buf bytes.Buffer
	encoder := xml.NewEncoder(&buf)
	encoder.Indent("", "  ")
	if err := xmlization.Marshal(encoder, env, true); err != nil {
		return nil, err
	}
	return buf.Bytes(), nil
}
```

#### De-serialize from XML

```go
func decodeXML(data []byte) (types.IClass, error) {
	decoder := xml.NewDecoder(bytes.NewReader(data))
	return xmlization.Unmarshal(decoder)
}
```

`Unmarshal` returns a `types.IClass`. Use a type assertion such as `env, ok := instance.(types.IEnvironment)` when the caller expects a particular type.

### Work with V3.2 API payloads

A ValueOnly response from a list of submodels can be represented as a `GetSubmodelsValueResult`. Each item in `Result()` is an open JSON object.

```go
result := types.NewGetSubmodelsValueResult(types.NewPagingMetadata())
result.SetResult([]types.JsonObject{
	{"Temperature": 21.5, "Unit": "°C"},
})
```

For an IDTA ValueOnly HTTP response, convert the result with `jsonization.ToJsonable`, encode it with `encoding/json`, and send it as `application/json`, as defined in [IDTA Part 2][idta-api-value-only].

For integrations that explicitly agree to use the AAS Core Works XML-RPC convention, `xmlization.Marshal` can also serialize the result as XML. [`xmlrpc`][pkg-xmlrpc] represents object entries as `<member>` elements and uses value elements such as `<string>`, `<double>`, `<array>`, and `<struct>`. JSON null uses `<nil/>`.

### Enhancing

Use [`enhancing`][pkg-enhancing] to attach application data to model instances, such as a parent pointer or a display label. `Wrap` walks the tree and calls your factory for each instance. The factory returns the enhancement and a boolean that selects whether to wrap that instance.

```go
wrapped := enhancing.Wrap[string](env, func(instance types.IClass) (string, bool) {
	submodel, ok := instance.(types.ISubmodel)
	if !ok {
		return "", false
	}
	return "Measurements " + submodel.ID(), true
})

first := wrapped.(types.IEnvironment).Submodels()[0]
if label, ok := enhancing.Unwrap[string](first); ok {
	fmt.Println(label)
}
```

Use the returned root to traverse the wrapped model. Wrapping can update descendants in place. Apply a given enhancement type once per instance. Wrapping an instance already wrapped with that type panics.

## API

| Package | Purpose |
| --- | --- |
| [`types`][pkg-types] | Model interfaces, concrete types, constructors, and enumerations |
| [`constants`][pkg-constants] | Named sets defined by the metamodel |
| [`stringification`][pkg-stringification] | Conversions between enumeration values and their wire names |
| [`verification`][pkg-verification] | Model constraint verification |
| [`reporting`][pkg-reporting] | Paths for diagnostics and their text representations |
| [`jsonization`][pkg-jsonization] | Conversion between model instances and JSON-compatible Go values |
| [`xmlization`][pkg-xmlization] | XML reading and writing for model instances |
| [`xmlrpc`][pkg-xmlrpc] | XML encoding and decoding of open JSON values |
| [`enhancing`][pkg-enhancing] | Wrappers for attaching application data to model instances |

## Design Decisions

### Enumeration Literals as Numbers

Enumerations use named integer types for comparisons in Go. Serializers and `stringification` translate them to the names defined by the metamodel.

### Inheritance Hierarchy

Go interfaces represent the metamodel hierarchy. For example, `IProperty` extends `IDataElement`, which extends `ISubmodelElement`. A `*Property` can therefore appear in a submodel's list of elements. Concrete structs store the data and implement the interfaces.

### Interface Names

Generated interfaces use the `I` prefix to distinguish them from concrete types. For example, `ISubmodel` is the interface implemented by `*Submodel`.

## Contributing Guide

### Issues

Open an [issue][issues] to report a bug or propose a change. For a bug, include a minimal example and the behavior you expected.

### SDK Code Generation

The SDK is generated from the metamodel in [aas-core-meta][aas-core-meta] using [aas-core-codegen][aas-core-codegen]. Changes to model definitions belong in the metamodel. Changes to how Go code is emitted belong in the generator.

To regenerate the SDK, use Python 3.12 in a virtual environment and Go 1.26 or later for `goimports`. From the repository root, run these commands.

```sh
python -m pip install -r _dev_scripts/requirements.txt
python _dev_scripts/regenerate.py code
```

The script fetches the pinned V3.2 metamodel, generates the SDK with the pinned codegen version, and formats the result with a pinned `goimports`. Use `code --output-dir <directory>` to inspect the generated files separately.

### Running the Tests

Run the tests from the root of a repository checkout. The tests require the path to `testdata`. With recording mode set to `0`, they compare their results with the checked-in expected outputs.

In PowerShell, run these commands.

```powershell
$env:GITHUB_COM_ECLIPSE_AASCW_AAS_CORE3_2_GOLANG_TEST_DATA_DIR = "$PWD/testdata"
$env:GITHUB_COM_ECLIPSE_AASCW_AAS_CORE3_2_GOLANG_TEST_RECORD_MODE = '0'
go test ./...
```

In a POSIX shell such as Bash, run these commands.

```sh
export GITHUB_COM_ECLIPSE_AASCW_AAS_CORE3_2_GOLANG_TEST_DATA_DIR="$PWD/testdata"
export GITHUB_COM_ECLIPSE_AASCW_AAS_CORE3_2_GOLANG_TEST_RECORD_MODE=0
go test ./...
```

Use [recording mode](#test-data-and-recording) when you need to update the expected outputs.

### Test Data and Recording

The shared JSON and XML fixtures in [`testdata/`](testdata/) come from [aas-core-testdatagen][aas-core-testdatagen]. To reproduce the complete test data, download the pinned V3.2 fixture release into a new directory and record the Go-specific expected outputs there.

```sh
python _dev_scripts/regenerate.py fixtures --output-dir ../aas-go-testdata
python _dev_scripts/regenerate.py record --test-data-dir ../aas-go-testdata
```

The `record` command enables recording mode and writes expected outputs to the supplied directory. Review the recorded error messages and traversal results before bringing the refreshed data into the repository. Keep `testdata/go.mod` when updating the checked-in fixtures so they stay out of SDK module downloads.

### Pull Requests

Open a pull request from a feature branch and link any related issue. Give the commit an imperative subject and use the body to explain the reason for the change.

## Change Log

See [CHANGELOG.md](CHANGELOG.md) for the changes in each release.

[aas-core-meta]: https://github.com/eclipse-aascw/aas-core-meta
[aas-core-codegen]: https://github.com/eclipse-aascw/aas-core-codegen
[aas-core-testdatagen]: https://github.com/eclipse-aascw/aas-core-testdatagen
[eclipse-aas-core-works]: https://projects.eclipse.org/projects/dt.aascw
[idta-api-value-only]: https://industrialdigitaltwin.io/aas-specifications/IDTA-01002/v3.2/specification/interfaces-operation-parameters.html#enumeration-content
[issues]: https://github.com/eclipse-aascw/aas-core3.2-golang/issues
[pkg-types]: https://pkg.go.dev/github.com/eclipse-aascw/aas-core3.2-golang/types
[pkg-constants]: https://pkg.go.dev/github.com/eclipse-aascw/aas-core3.2-golang/constants
[pkg-stringification]: https://pkg.go.dev/github.com/eclipse-aascw/aas-core3.2-golang/stringification
[pkg-verification]: https://pkg.go.dev/github.com/eclipse-aascw/aas-core3.2-golang/verification
[pkg-reporting]: https://pkg.go.dev/github.com/eclipse-aascw/aas-core3.2-golang/reporting
[pkg-jsonization]: https://pkg.go.dev/github.com/eclipse-aascw/aas-core3.2-golang/jsonization
[pkg-xmlization]: https://pkg.go.dev/github.com/eclipse-aascw/aas-core3.2-golang/xmlization
[pkg-xmlrpc]: https://pkg.go.dev/github.com/eclipse-aascw/aas-core3.2-golang/xmlrpc
[pkg-enhancing]: https://pkg.go.dev/github.com/eclipse-aascw/aas-core3.2-golang/enhancing

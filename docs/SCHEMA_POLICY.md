# Schema Policy

Portable exchange objects use semantic schema identifiers:

```text
agent-portability-kit/<object>/v<major>.<minor>
```

- Unknown major versions are rejected.
- Readers may migrate older minor versions within the supported major.
- Writers emit only the current minor version.
- Breaking field meaning, required-field, or transport-shape changes require a
  new major version.
- Runtime models and JSON Schemas must have conformance tests.
- Known object shapes are closed. Source-specific extensions belong in an
  explicitly named metadata object and must not affect portable semantics.

Schema migrations are pure functions. They do not read host configuration,
environment variables, or the network.

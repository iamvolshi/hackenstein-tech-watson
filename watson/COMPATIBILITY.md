# Compatibility Policy

Watson follows [Semantic Versioning](https://semver.org/) for all public packages.

## Package Versions

| Package | Version |
|---------|---------|
| `@archetron/watson-protocol` | 1.1.0 |
| `@archetron/watson-sdk` | 1.1.0 |

Protocol and SDK versions are kept in sync. A given SDK version implements exactly one protocol version.

## Protocol Compatibility

### Within a Major Version (1.x)

- **Additive changes only**: New optional fields, new error subclasses, new progress event types
- **No breaking changes**: Existing fields, enums, and method signatures remain stable
- **Backward compatible**: Consumers built against Protocol 1.0.0 will work with Protocol 1.x

### Across Major Versions

A major version increment (2.0.0) may introduce breaking changes to:
- `IWatsonProtocol` interface signatures
- Protocol model field names or types
- Enum values
- Error class hierarchy

Consumers must update their code when upgrading across major versions.

## SDK Compatibility

### Within a Major Version (1.x)

- **Additive changes only**: New optional parameters, new convenience methods
- **No breaking changes**: Existing method signatures and return types remain stable
- **Backward compatible**: Consumers built against SDK 1.0.0 will work with SDK 1.x

### Across Major Versions

A major version increment (2.0.0) may introduce breaking changes to:
- `WatsonClient` constructor options
- Public method signatures
- Return types

## Deprecation Policy

- Deprecated APIs are marked with `@deprecated` JSDoc tags
- Deprecation warnings are emitted at runtime where applicable
- Deprecated APIs remain available for at least one full minor version cycle
- Removal of deprecated APIs requires a major version increment

## Supported Versions

| Version | Status | Support |
|---------|--------|---------|
| 1.x | Active | Bug fixes, security patches |
| 0.x | End of Life | No support |

## Version Selection

Consumers should depend on the exact major version:

```json
{
  "dependencies": {
    "@archetron/watson-protocol": "^1.0.0",
    "@archetron/watson-sdk": "^1.0.0"
  }
```

The `^` (caret) range allows patch and minor updates within the 1.x line, ensuring backward compatibility.

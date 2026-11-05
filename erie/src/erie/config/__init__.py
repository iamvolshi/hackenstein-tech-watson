"""Configuration package.

Configuration abstractions only: contracts for loading and reading
configuration. No environment, YAML, TOML, or JSON parsing exists yet. Concrete
parsers are adapters that implement these contracts.
"""

from erie.config.contracts import ConfigLoader, Configuration

__all__ = ["ConfigLoader", "Configuration"]

class EspnConfigError(ValueError):
    """Raised when required ESPN connection settings are missing or invalid."""


class EspnConnectionError(RuntimeError):
    """Raised when ESPN rejects or cannot complete a fantasy request."""

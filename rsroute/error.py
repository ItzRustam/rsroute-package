"""
@ItzRustam
Copied from RSRoute source - rsKind
"""
"BaseErrors for RSRoute"

class RSRouteError(Exception):
    """Base exception for all RSRoute exceptions."""

    status_code = 500


class AuthenticationError(RSRouteError):
    """Raised when authentication fails."""

    status_code = 401



class InvalidAPIkey(RSRouteError):
    """Raised when the API key is Invalid or Not Given"""

    status_code = 503


class InvalidRequest(RSRouteError):
    """Raised when a request is invalid."""

    status_code = 400

class SchemaError(RSRouteError):
    "Raised when request schema is incorrect"

    status_code = 422

class TimeOutError(RSRouteError):
    "Raised when Provider timeouts from server"

    status_code = 504

class RateLimitError(RSRouteError):
    """Raised when Rate limits Occurs"""

    status_code = 429

class UnknownError(RSRouteError):
    """When Unexpected Error happens"""

if __name__ == "__main__":
    raise InvalidAPIkey("Brain API not found.")
"""
Author - @ItzRustam
Project - rsroute-package 

"""

"""Complete Error Classifier from turning status code to error for rsroute python package"""

from rsroute.error import (
    RSRouteError,
    AuthenticationError,
    InvalidAPIkey,
    InvalidRequest,
    SchemaError,
    TimeOutError,
    RateLimitError,
    UnknownError
)

"""
500 -> server error -> RSRouteError
401 -> auth error -> AuthError
503 -> No API provided in .env -> InvalidAPIKey
400 -> Bad request -> InvalidRequest
422 -> Invalid schema -> schemaError (in base handle)
504 -> server returned timeout -> TimeOutError
429 -> when provider rate limits -> RateLimitError

Other -> I don't know then -> UnknownError
"""

def verify_status(status_code : int, error_message : str) -> None:

    if status_code == 200:
        return None

    _ERROR_ = {
        500: RSRouteError,
        401: AuthenticationError,
        503: InvalidAPIkey,
        400: InvalidRequest,
        504: TimeOutError,
        429: RateLimitError
    }

    if status_code in _ERROR_:
        error = _ERROR_.get(status_code)
        raise error(f"status_code: {status_code}, server returned: {error_message}")
    else:
        raise UnknownError(f"status_code: {status_code}, server returned: {error_message}")


if __name__ == "__main__":
    try: 
        verify_status(401, error_message="Testing...")

    except AuthenticationError:
        print("PASSED")

    else:
        print("FAILED")
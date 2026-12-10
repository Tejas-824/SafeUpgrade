# Our own exception type so parsers can fail with a clear code + HTTP status the API can return.
class DependencyParseError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 422) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
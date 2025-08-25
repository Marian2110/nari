class VectorSearchError(Exception):
    """Raised when a vector search operation fails."""

    def __init__(self, message: str = "Vector search operation failed", error_code: str = None):
        self.message = message
        self.error_code = error_code
        super().__init__(self.message)


class EmbeddingError(Exception):
    """Raised when an embedding operation fails."""

    def __init__(self, message: str = "Embedding operation failed", error_code: str = None):
        self.message = message
        self.error_code = error_code
        super().__init__(self.message)


class OpenAIError(Exception):
    """Raised when an OpenAI API operation fails."""

    def __init__(self, message: str = "OpenAI API operation failed", error_code: str = None, status_code: int = None):
        self.message = message
        self.error_code = error_code
        self.status_code = status_code
        super().__init__(self.message)


class HTTPException(Exception):
    """Custom HTTP exception that mimics FastAPI's HTTPException.

    This exception can be raised with a status code and detail message.
    """

    def __init__(self, status_code: int, detail: str = None):
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"{status_code}: {detail}" if detail else str(status_code))

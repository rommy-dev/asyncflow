class FileNotFoundError(Exception):
    """Raised when a requested file does not exist."""


class UnsupportedFileTypeError(Exception):
    """Raised when the uploaded file type is not allowed."""

    def __init__(self, content_type: str) -> None:
        self.content_type = content_type
        super().__init__(f"Type de fichier non supporté : {content_type}")


class JobNotFoundError(Exception):
    """Raised when a requested job does not exist."""


class EmailAlreadyRegisteredError(Exception):
    """Raised when a user tries to register with an email that already exists."""


class InvalidCredentialsError(Exception):
    """Raised when a user provides invalid credentials during login."""

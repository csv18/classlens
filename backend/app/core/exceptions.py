class ClassLensException(Exception):
    """Base exception for ClassLens AI."""

    def __init__(
        self,
        message: str,
        error_code: str = "CLASSLENS_ERROR",
        status_code: int = 400,
    ) -> None:
        self.message = message
        self.error_code = error_code
        self.status_code = status_code
        super().__init__(message)


class InvalidVideoException(ClassLensException):
    def __init__(self, message: str = "Invalid video file") -> None:
        super().__init__(message, "INVALID_VIDEO", 400)


class InvalidTranscriptException(ClassLensException):
    def __init__(self, message: str = "Invalid transcript file") -> None:
        super().__init__(message, "INVALID_TRANSCRIPT", 400)


class UnsupportedFormatException(ClassLensException):
    def __init__(self, message: str = "Unsupported file format") -> None:
        super().__init__(message, "UNSUPPORTED_FORMAT", 415)


class FileTooLargeException(ClassLensException):
    def __init__(self, message: str = "Uploaded file exceeds the size limit") -> None:
        super().__init__(message, "FILE_TOO_LARGE", 413)


class EmptyUploadException(ClassLensException):
    def __init__(self, message: str = "Uploaded file is empty") -> None:
        super().__init__(message, "EMPTY_UPLOAD", 400)


class MediaProcessingException(ClassLensException):
    def __init__(self, message: str = "Unable to process video") -> None:
        super().__init__(message, "MEDIA_PROCESSING_ERROR", 422)


class AudioProcessingException(ClassLensException):
    def __init__(self, message: str = "Unable to extract audio") -> None:
        super().__init__(message, "AUDIO_PROCESSING_ERROR", 422)


class StorageException(ClassLensException):
    def __init__(self, message: str = "Unable to store uploaded file") -> None:
        super().__init__(message, "STORAGE_ERROR", 500)


class AssessmentException(ClassLensException):
    def __init__(self, message: str = "Assessment failed") -> None:
        super().__init__(message, "ASSESSMENT_ERROR", 422)


class AIProviderException(ClassLensException):
    def __init__(self, message: str = "AI provider error") -> None:
        super().__init__(message, "AI_PROVIDER_ERROR", 502)

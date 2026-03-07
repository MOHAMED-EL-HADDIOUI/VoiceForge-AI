from __future__ import annotations


class VoiceForgeError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        status_code: int = 0,
        code: str = "voiceforge_error",
        details: object | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.details = details


class APIRequestError(VoiceForgeError):
    def __init__(self, message: str, *, status_code: int, details: object | None = None) -> None:
        super().__init__(
            message,
            status_code=status_code,
            code="api_request_error",
            details=details,
        )


class StreamingNotAvailableError(VoiceForgeError):
    def __init__(self, message: str = "Install streaming extras to use conversation streaming.") -> None:
        super().__init__(message, code="streaming_not_available")

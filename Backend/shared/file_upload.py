"""
File Upload Validation
Comprehensive file upload validation and security
"""
from __future__ import annotations

import hashlib
import logging
import mimetypes
import os
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from fastapi import HTTPException, UploadFile

LOGGER = logging.getLogger("voiceforge.file_upload")


@dataclass
class FileValidationConfig:
    """File validation configuration"""
    max_size_bytes: int = 100 * 1024 * 1024  # 100 MB
    allowed_extensions: set[str] | None = None
    allowed_mime_types: set[str] | None = None
    scan_for_malware: bool = False
    check_magic_bytes: bool = True
    sanitize_filename: bool = True


# Common file type configurations

AUDIO_FILE_CONFIG = FileValidationConfig(
    max_size_bytes=50 * 1024 * 1024,  # 50 MB
    allowed_extensions={".wav", ".mp3", ".ogg", ".flac", ".m4a", ".aac"},
    allowed_mime_types={
        "audio/wav",
        "audio/wave",
        "audio/x-wav",
        "audio/mpeg",
        "audio/mp3",
        "audio/ogg",
        "audio/flac",
        "audio/m4a",
        "audio/aac",
    },
)

IMAGE_FILE_CONFIG = FileValidationConfig(
    max_size_bytes=10 * 1024 * 1024,  # 10 MB
    allowed_extensions={".jpg", ".jpeg", ".png", ".gif", ".webp"},
    allowed_mime_types={
        "image/jpeg",
        "image/png",
        "image/gif",
        "image/webp",
    },
)

DOCUMENT_FILE_CONFIG = FileValidationConfig(
    max_size_bytes=20 * 1024 * 1024,  # 20 MB
    allowed_extensions={".pdf", ".txt", ".md", ".doc", ".docx"},
    allowed_mime_types={
        "application/pdf",
        "text/plain",
        "text/markdown",
        "application/msword",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    },
)


# Magic bytes for file type detection
MAGIC_BYTES = {
    "wav": [b"RIFF", b"WAVE"],
    "mp3": [b"\xFF\xFB", b"\xFF\xF3", b"\xFF\xF2", b"ID3"],
    "ogg": [b"OggS"],
    "flac": [b"fLaC"],
    "png": [b"\x89PNG"],
    "jpg": [b"\xFF\xD8\xFF"],
    "gif": [b"GIF87a", b"GIF89a"],
    "pdf": [b"%PDF"],
    "zip": [b"PK\x03\x04"],
}


def sanitize_filename(filename: str) -> str:
    """
    Sanitize filename to prevent path traversal and other attacks
    
    Args:
        filename: Original filename
    
    Returns:
        Sanitized filename
    """
    # Remove path components
    filename = os.path.basename(filename)
    
    # Remove null bytes
    filename = filename.replace("\x00", "")
    
    # Replace dangerous characters
    dangerous_chars = ["<", ">", ":", '"', "/", "\\", "|", "?", "*"]
    for char in dangerous_chars:
        filename = filename.replace(char, "_")
    
    # Remove leading/trailing dots and spaces
    filename = filename.strip(". ")
    
    # Ensure filename is not empty
    if not filename:
        filename = "unnamed"
    
    # Limit length
    if len(filename) > 255:
        name, ext = os.path.splitext(filename)
        filename = name[:255 - len(ext)] + ext
    
    return filename


def check_file_extension(filename: str, allowed_extensions: set[str]) -> bool:
    """
    Check if file extension is allowed
    
    Args:
        filename: Filename to check
        allowed_extensions: Set of allowed extensions (with dots)
    
    Returns:
        True if allowed, False otherwise
    """
    ext = os.path.splitext(filename)[1].lower()
    return ext in allowed_extensions


def check_mime_type(content_type: str, allowed_mime_types: set[str]) -> bool:
    """
    Check if MIME type is allowed
    
    Args:
        content_type: Content type to check
        allowed_mime_types: Set of allowed MIME types
    
    Returns:
        True if allowed, False otherwise
    """
    # Extract base MIME type (ignore parameters)
    mime_type = content_type.split(";")[0].strip().lower()
    return mime_type in allowed_mime_types


def detect_file_type_from_magic_bytes(file_content: bytes) -> str | None:
    """
    Detect file type from magic bytes
    
    Args:
        file_content: File content (first few bytes)
    
    Returns:
        Detected file type or None
    """
    for file_type, magic_list in MAGIC_BYTES.items():
        for magic in magic_list:
            if file_content.startswith(magic):
                return file_type
    
    return None


def calculate_file_hash(file_content: bytes, algorithm: str = "sha256") -> str:
    """
    Calculate file hash
    
    Args:
        file_content: File content
        algorithm: Hash algorithm (md5, sha1, sha256)
    
    Returns:
        File hash
    """
    if algorithm == "md5":
        return hashlib.md5(file_content).hexdigest()
    elif algorithm == "sha1":
        return hashlib.sha1(file_content).hexdigest()
    elif algorithm == "sha256":
        return hashlib.sha256(file_content).hexdigest()
    else:
        raise ValueError(f"Unsupported hash algorithm: {algorithm}")


async def validate_upload_file(
    file: UploadFile,
    config: FileValidationConfig,
) -> tuple[bytes, str]:
    """
    Validate uploaded file
    
    Args:
        file: Uploaded file
        config: Validation configuration
    
    Returns:
        Tuple of (file_content, sanitized_filename)
    
    Raises:
        HTTPException: If validation fails
    """
    # Sanitize filename
    if config.sanitize_filename:
        filename = sanitize_filename(file.filename or "unnamed")
    else:
        filename = file.filename or "unnamed"
    
    # Check extension
    if config.allowed_extensions:
        if not check_file_extension(filename, config.allowed_extensions):
            ext = os.path.splitext(filename)[1]
            raise HTTPException(
                status_code=400,
                detail=f"File extension '{ext}' is not allowed. "
                       f"Allowed extensions: {', '.join(config.allowed_extensions)}",
            )
    
    # Check MIME type
    if config.allowed_mime_types and file.content_type:
        if not check_mime_type(file.content_type, config.allowed_mime_types):
            raise HTTPException(
                status_code=400,
                detail=f"MIME type '{file.content_type}' is not allowed. "
                       f"Allowed types: {', '.join(config.allowed_mime_types)}",
            )
    
    # Read file content
    file_content = await file.read()
    file_size = len(file_content)
    
    # Check file size
    if file_size > config.max_size_bytes:
        max_mb = config.max_size_bytes / (1024 * 1024)
        actual_mb = file_size / (1024 * 1024)
        raise HTTPException(
            status_code=413,
            detail=f"File size {actual_mb:.2f} MB exceeds maximum allowed size of {max_mb:.2f} MB",
        )
    
    # Check if file is empty
    if file_size == 0:
        raise HTTPException(
            status_code=400,
            detail="File is empty",
        )
    
    # Check magic bytes
    if config.check_magic_bytes:
        detected_type = detect_file_type_from_magic_bytes(file_content[:512])
        
        if detected_type:
            # Verify detected type matches extension
            ext = os.path.splitext(filename)[1].lower().lstrip(".")
            if ext != detected_type and ext not in ["jpeg", "jpg"]:  # jpg/jpeg are equivalent
                LOGGER.warning(
                    f"file_type_mismatch filename={filename} "
                    f"extension={ext} detected={detected_type}"
                )
    
    LOGGER.info(
        f"file_validated filename={filename} size={file_size} "
        f"content_type={file.content_type}"
    )
    
    return file_content, filename


async def save_upload_file(
    file: UploadFile,
    upload_dir: Path,
    config: FileValidationConfig,
    generate_unique_name: bool = True,
) -> tuple[Path, str]:
    """
    Validate and save uploaded file
    
    Args:
        file: Uploaded file
        upload_dir: Directory to save file
        config: Validation configuration
        generate_unique_name: Generate unique filename
    
    Returns:
        Tuple of (file_path, original_filename)
    
    Raises:
        HTTPException: If validation fails
    """
    # Validate file
    file_content, filename = await validate_upload_file(file, config)
    
    # Generate unique filename if requested
    if generate_unique_name:
        import uuid
        ext = os.path.splitext(filename)[1]
        unique_filename = f"{uuid.uuid4().hex}{ext}"
    else:
        unique_filename = filename
    
    # Ensure upload directory exists
    upload_dir.mkdir(parents=True, exist_ok=True)
    
    # Save file
    file_path = upload_dir / unique_filename
    
    with open(file_path, "wb") as f:
        f.write(file_content)
    
    LOGGER.info(f"file_saved path={file_path} original={filename}")
    
    return file_path, filename


def get_file_info(file_path: Path) -> dict[str, any]:
    """
    Get file information
    
    Args:
        file_path: Path to file
    
    Returns:
        File information dictionary
    """
    stat = file_path.stat()
    
    return {
        "filename": file_path.name,
        "size_bytes": stat.st_size,
        "size_mb": stat.st_size / (1024 * 1024),
        "created_at": stat.st_ctime,
        "modified_at": stat.st_mtime,
        "extension": file_path.suffix,
        "mime_type": mimetypes.guess_type(str(file_path))[0],
    }


# Example usage:
"""
from fastapi import FastAPI, UploadFile, File
from Backend.shared.file_upload import (
    validate_upload_file,
    save_upload_file,
    AUDIO_FILE_CONFIG,
)

app = FastAPI()

@app.post("/upload/audio")
async def upload_audio(file: UploadFile = File(...)):
    # Validate and save file
    file_path, original_filename = await save_upload_file(
        file=file,
        upload_dir=Path("uploads/audio"),
        config=AUDIO_FILE_CONFIG,
        generate_unique_name=True,
    )
    
    return {
        "filename": original_filename,
        "path": str(file_path),
        "size": file_path.stat().st_size,
    }

@app.post("/upload/validate")
async def validate_audio(file: UploadFile = File(...)):
    # Just validate without saving
    file_content, filename = await validate_upload_file(
        file=file,
        config=AUDIO_FILE_CONFIG,
    )
    
    return {
        "filename": filename,
        "size": len(file_content),
        "valid": True,
    }
"""

"""Input sanitization utilities for security"""
from __future__ import annotations

import html
import re
from typing import Any


# Allowed HTML tags for rich text (very restrictive)
ALLOWED_TAGS = {'b', 'i', 'u', 'em', 'strong', 'a', 'p', 'br'}
ALLOWED_ATTRIBUTES = {'a': ['href', 'title']}

# Dangerous patterns
SQL_INJECTION_PATTERNS = [
    r"(\bUNION\b.*\bSELECT\b)",
    r"(\bDROP\b.*\bTABLE\b)",
    r"(\bINSERT\b.*\bINTO\b)",
    r"(\bDELETE\b.*\bFROM\b)",
    r"(\bUPDATE\b.*\bSET\b)",
    r"(--\s*$)",
    r"(;\s*DROP\b)",
]

XSS_PATTERNS = [
    r"<script[^>]*>.*?</script>",
    r"javascript:",
    r"on\w+\s*=",
    r"<iframe[^>]*>",
]

# Compile patterns for performance
SQL_INJECTION_REGEX = [re.compile(pattern, re.IGNORECASE) for pattern in SQL_INJECTION_PATTERNS]
XSS_REGEX = [re.compile(pattern, re.IGNORECASE) for pattern in XSS_PATTERNS]


def sanitize_string(text: str, max_length: int | None = None) -> str:
    """
    Sanitize a string by escaping HTML entities
    
    Args:
        text: Input string
        max_length: Maximum allowed length
        
    Returns:
        Sanitized string
    """
    if not isinstance(text, str):
        return str(text)
    
    # Escape HTML entities
    sanitized = html.escape(text, quote=True)
    
    # Truncate if needed
    if max_length and len(sanitized) > max_length:
        sanitized = sanitized[:max_length]
    
    return sanitized


def sanitize_html(text: str, allowed_tags: set[str] | None = None) -> str:
    """
    Sanitize HTML by removing dangerous tags and attributes
    
    Args:
        text: HTML string
        allowed_tags: Set of allowed HTML tags
        
    Returns:
        Sanitized HTML string
    """
    if not isinstance(text, str):
        return str(text)
    
    tags = allowed_tags or ALLOWED_TAGS
    
    # Remove script tags and their content
    text = re.sub(r'<script[^>]*>.*?</script>', '', text, flags=re.IGNORECASE | re.DOTALL)
    
    # Remove event handlers
    text = re.sub(r'\s*on\w+\s*=\s*["\'][^"\']*["\']', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\s*on\w+\s*=\s*[^>\s]+', '', text, flags=re.IGNORECASE)
    
    # Remove javascript: protocol
    text = re.sub(r'javascript:', '', text, flags=re.IGNORECASE)
    
    # Remove dangerous tags
    dangerous_tags = ['script', 'iframe', 'object', 'embed', 'applet', 'meta', 'link', 'style']
    for tag in dangerous_tags:
        text = re.sub(f'<{tag}[^>]*>.*?</{tag}>', '', text, flags=re.IGNORECASE | re.DOTALL)
        text = re.sub(f'<{tag}[^>]*/?>', '', text, flags=re.IGNORECASE)
    
    return text


def sanitize_dict(data: dict[str, Any], max_depth: int = 10) -> dict[str, Any]:
    """
    Recursively sanitize dictionary values
    
    Args:
        data: Input dictionary
        max_depth: Maximum recursion depth
        
    Returns:
        Sanitized dictionary
    """
    if max_depth <= 0:
        return {}
    
    sanitized = {}
    for key, value in data.items():
        # Sanitize key
        safe_key = sanitize_string(str(key), max_length=256)
        
        # Sanitize value based on type
        if isinstance(value, str):
            sanitized[safe_key] = sanitize_string(value)
        elif isinstance(value, dict):
            sanitized[safe_key] = sanitize_dict(value, max_depth - 1)
        elif isinstance(value, list):
            sanitized[safe_key] = sanitize_list(value, max_depth - 1)
        elif isinstance(value, (int, float, bool)) or value is None:
            sanitized[safe_key] = value
        else:
            # Convert unknown types to string and sanitize
            sanitized[safe_key] = sanitize_string(str(value))
    
    return sanitized


def sanitize_list(data: list[Any], max_depth: int = 10) -> list[Any]:
    """
    Recursively sanitize list items
    
    Args:
        data: Input list
        max_depth: Maximum recursion depth
        
    Returns:
        Sanitized list
    """
    if max_depth <= 0:
        return []
    
    sanitized = []
    for item in data:
        if isinstance(item, str):
            sanitized.append(sanitize_string(item))
        elif isinstance(item, dict):
            sanitized.append(sanitize_dict(item, max_depth - 1))
        elif isinstance(item, list):
            sanitized.append(sanitize_list(item, max_depth - 1))
        elif isinstance(item, (int, float, bool)) or item is None:
            sanitized.append(item)
        else:
            sanitized.append(sanitize_string(str(item)))
    
    return sanitized


def detect_sql_injection(text: str) -> bool:
    """
    Detect potential SQL injection attempts
    
    Args:
        text: Input string
        
    Returns:
        True if SQL injection detected
    """
    if not isinstance(text, str):
        return False
    
    for pattern in SQL_INJECTION_REGEX:
        if pattern.search(text):
            return True
    
    return False


def detect_xss(text: str) -> bool:
    """
    Detect potential XSS attempts
    
    Args:
        text: Input string
        
    Returns:
        True if XSS detected
    """
    if not isinstance(text, str):
        return False
    
    for pattern in XSS_REGEX:
        if pattern.search(text):
            return True
    
    return False


def validate_email(email: str) -> bool:
    """
    Validate email format
    
    Args:
        email: Email string
        
    Returns:
        True if valid email format
    """
    if not isinstance(email, str):
        return False
    
    # Simple email validation
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))


def validate_url(url: str, allowed_schemes: set[str] | None = None) -> bool:
    """
    Validate URL format and scheme
    
    Args:
        url: URL string
        allowed_schemes: Set of allowed URL schemes (default: http, https)
        
    Returns:
        True if valid URL
    """
    if not isinstance(url, str):
        return False
    
    schemes = allowed_schemes or {'http', 'https'}
    
    # Check scheme
    if not any(url.startswith(f"{scheme}://") for scheme in schemes):
        return False
    
    # Basic URL validation
    pattern = r'^https?://[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}(/.*)?$'
    return bool(re.match(pattern, url))


def sanitize_filename(filename: str) -> str:
    """
    Sanitize filename to prevent directory traversal
    
    Args:
        filename: Input filename
        
    Returns:
        Sanitized filename
    """
    if not isinstance(filename, str):
        return "file"
    
    # Remove path separators
    filename = filename.replace('/', '_').replace('\\', '_')
    
    # Remove parent directory references
    filename = filename.replace('..', '_')
    
    # Remove null bytes
    filename = filename.replace('\x00', '')
    
    # Keep only alphanumeric, dash, underscore, and dot
    filename = re.sub(r'[^a-zA-Z0-9._-]', '_', filename)
    
    # Limit length
    if len(filename) > 255:
        name, ext = filename.rsplit('.', 1) if '.' in filename else (filename, '')
        filename = name[:250] + ('.' + ext if ext else '')
    
    return filename or "file"


def sanitize_json_payload(payload: Any) -> Any:
    """
    Sanitize JSON payload for API requests
    
    Args:
        payload: JSON payload
        
    Returns:
        Sanitized payload
    """
    # Check for SQL injection in string values
    def check_strings(obj: Any) -> None:
        if isinstance(obj, str):
            if detect_sql_injection(obj):
                raise ValueError("Potential SQL injection detected")
            if detect_xss(obj):
                raise ValueError("Potential XSS detected")
        elif isinstance(obj, dict):
            for value in obj.values():
                check_strings(value)
        elif isinstance(obj, list):
            for item in obj:
                check_strings(item)
    
    check_strings(payload)

    if isinstance(payload, dict):
        return sanitize_dict(payload)
    if isinstance(payload, list):
        return sanitize_list(payload)
    if isinstance(payload, str):
        return sanitize_string(payload)
    return payload


class SanitizationError(Exception):
    """Raised when sanitization detects malicious input"""
    pass


def strict_sanitize(text: str, field_name: str = "input") -> str:
    """
    Strict sanitization that raises exception on malicious input
    
    Args:
        text: Input string
        field_name: Name of the field for error messages
        
    Returns:
        Sanitized string
        
    Raises:
        SanitizationError: If malicious input detected
    """
    if not isinstance(text, str):
        text = str(text)
    
    if detect_sql_injection(text):
        raise SanitizationError(f"SQL injection detected in {field_name}")
    
    if detect_xss(text):
        raise SanitizationError(f"XSS attempt detected in {field_name}")
    
    return sanitize_string(text)

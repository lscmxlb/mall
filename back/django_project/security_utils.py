"""
Security utilities for input validation, XSS protection, and data sanitization.
"""
import re
import html
import json
from typing import Dict, Any, List, Tuple, Optional
from dataclasses import dataclass

@dataclass
class ValidationResult:
    """Result of input validation"""
    is_valid: bool
    sanitized: str
    errors: List[str]

def validate_input(
    input_str: str,
    max_length: int = 1000,
    allow_html: bool = False,
    allowed_tags: List[str] = None,
    pattern: str = None,
    required: bool = False
) -> ValidationResult:
    """
    Validate and sanitize input string.
    
    Args:
        input_str: Input string to validate
        max_length: Maximum allowed length
        allow_html: Whether to allow HTML content
        allowed_tags: List of allowed HTML tags (if allow_html=True)
        pattern: Regular expression pattern to match against
        required: Whether the input is required (non-empty)
        
    Returns:
        ValidationResult with validation status, sanitized string, and errors
    """
    errors = []
    sanitized = input_str
    
    # Required field validation
    if required and (not input_str or input_str.strip() == ''):
        errors.append('This field is required')
    
    # Length validation
    if len(input_str) > max_length:
        errors.append(f'Input exceeds maximum length of {max_length} characters')
        sanitized = input_str[:max_length]
    
    # Pattern validation
    if pattern and not re.match(pattern, input_str):
        errors.append('Input does not match required pattern')
    
    # HTML validation
    if not allow_html and re.search(r'<[^>]+>', input_str):
        errors.append('HTML content is not allowed')
        sanitized = escape_html(input_str)
    elif allow_html and allowed_tags:
        # Sanitize HTML by allowing only specified tags
        sanitized = _sanitize_html(input_str, allowed_tags)
    
    return ValidationResult(
        is_valid=len(errors) == 0,
        sanitized=sanitized,
        errors=errors
    )

def escape_html(text: str) -> str:
    """
    Escape HTML special characters to prevent XSS attacks.
    
    Args:
        text: Text to escape
        
    Returns:
        Escaped text safe for HTML output
    """
    if not isinstance(text, str):
        return str(text)
    
    return html.escape(text, quote=True)

def _sanitize_html(html_content: str, allowed_tags: List[str]) -> str:
    """
    Sanitize HTML content by allowing only specified tags.
    
    Args:
        html_content: HTML content to sanitize
        allowed_tags: List of allowed tag names
        
    Returns:
        Sanitized HTML content
    """
    if not allowed_tags:
        return escape_html(html_content)
    
    # Create regex pattern for allowed tags
    allowed_pattern = '|'.join(re.escape(tag) for tag in allowed_tags)
    tag_pattern = f'<(/?)({allowed_pattern})([^>]*)>'
    
    def replace_tag(match):
        closing = match.group(1)
        tag = match.group(2)
        attrs = match.group(3)
        # Sanitize attributes to prevent XSS
        sanitized_attrs = _sanitize_attributes(attrs)
        return f'<{closing}{tag}{sanitized_attrs}>'
    
    # Replace allowed tags, escape everything else
    result = re.sub(tag_pattern, replace_tag, html_content, flags=re.IGNORECASE)
    # Escape any remaining HTML
    result = re.sub(r'<[^>]+>', lambda m: escape_html(m.group(0)), result)
    
    return result

def _sanitize_attributes(attrs: str) -> str:
    """
    Sanitize HTML attributes to prevent XSS.
    
    Args:
        attrs: Attribute string from HTML tag
        
    Returns:
        Sanitized attribute string
    """
    if not attrs:
        return ''
    
    # Remove dangerous attributes
    dangerous_attrs = ['onload', 'onerror', 'onclick', 'onmouseover', 'javascript']
    attr_pattern = r'(\w+)=["\']?([^"\'>]*)["\']?'
    
    def sanitize_attr(match):
        attr_name = match.group(1).lower()
        attr_value = match.group(2)
        
        # Skip dangerous attributes
        if any(dangerous in attr_name for dangerous in dangerous_attrs):
            return ''
        
        # Sanitize attribute values
        if attr_name in ['href', 'src']:
            if not _is_safe_url(attr_value):
                return ''
        
        return f' {attr_name}="{escape_html(attr_value)}"'
    
    sanitized = re.sub(attr_pattern, sanitize_attr, attrs)
    return sanitized

def _is_safe_url(url: str) -> bool:
    """
    Check if URL is safe (doesn't contain javascript: or other dangerous protocols).
    
    Args:
        url: URL to check
        
    Returns:
        True if URL is safe, False otherwise
    """
    if not url:
        return False
    
    url_lower = url.lower().strip()
    
    # Check for dangerous protocols
    dangerous_protocols = ['javascript:', 'vbscript:', 'data:text/html', 'data:application/javascript']
    if any(url_lower.startswith(proto) for proto in dangerous_protocols):
        return False
    
    # Allow http, https, mailto, tel, and relative URLs
    safe_patterns = ['http://', 'https://', 'mailto:', 'tel:', '#', '/']
    if any(url_lower.startswith(pattern) for pattern in safe_patterns):
        return True
    
    # Allow relative URLs without protocol
    if url_lower.startswith('//'):
        return True
    
    return False

def is_safe_url(url: str) -> bool:
    """
    Public wrapper for _is_safe_url function.
    Check if URL is safe (doesn't contain javascript: or other dangerous protocols).
    
    Args:
        url: URL to check
        
    Returns:
        True if URL is safe, False otherwise
    """
    return _is_safe_url(url)

def detect_xss_attempt(input_str: str) -> bool:
    """
    Detect potential XSS attack attempts in input string.
    
    Args:
        input_str: Input string to check
        
    Returns:
        True if potential XSS detected, False otherwise
    """
    if not isinstance(input_str, str):
        return False
    
    xss_patterns = [
        r'<script.*?>.*?</script>',
        r'on\w+\s*=',
        r'javascript:',
        r'vbscript:',
        r'expression\(',
        r'eval\(',
        r'alert\(',
        r'document\.cookie',
        r'document\.write',
        r'window\.',
        r'<iframe',
        r'<object',
        r'<embed',
        r'data:text/html',
    ]
    
    input_lower = input_str.lower()
    return any(re.search(pattern, input_lower, re.IGNORECASE) for pattern in xss_patterns)

def sanitize_csv_data(data: List[List[Any]]) -> List[List[Any]]:
    """
    Sanitize CSV data to prevent CSV injection attacks.
    
    Args:
        data: 2D list of CSV data
        
    Returns:
        Sanitized CSV data
    """
    sanitized = []
    for row in data:
        sanitized_row = []
        for cell in row:
            if isinstance(cell, str):
                # Prevent formula injection
                if cell.startswith(('=', '+', '-', '@', '\t', '\r')):
                    cell = "'" + cell
                # Escape quotes
                cell = cell.replace('"', '""')
            sanitized_row.append(cell)
        sanitized.append(sanitized_row)
    return sanitized

def deep_sanitize(obj: Any) -> Any:
    """
    Recursively sanitize nested objects (dicts, lists) by escaping strings.
    
    Args:
        obj: Object to sanitize
        
    Returns:
        Sanitized object with all strings escaped
    """
    if isinstance(obj, str):
        return escape_html(obj)
    elif isinstance(obj, dict):
        return {key: deep_sanitize(value) for key, value in obj.items()}
    elif isinstance(obj, list):
        return [deep_sanitize(item) for item in obj]
    elif isinstance(obj, tuple):
        return tuple(deep_sanitize(item) for item in obj)
    else:
        return obj

# Security configuration constants
SECURITY_CONFIG = {
    'MAX_INPUT_LENGTH': 1000,
    'ALLOWED_HTML_TAGS': ['b', 'i', 'em', 'strong', 'p', 'br', 'span'],
    'DANGEROUS_PATTERNS': [
        r'<script.*?>.*?</script>',
        r'on\w+\s*=',
        r'javascript:',
        r'vbscript:',
        r'expression\(',
        r'eval\(',
        r'alert\(',
    ],
    'SAFE_URL_PROTOCOLS': ['http://', 'https://', 'mailto:', 'tel:', '#', '/'],
}
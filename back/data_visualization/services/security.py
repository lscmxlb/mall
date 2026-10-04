"""
Security utilities for data visualization
Implements input validation and output escaping
"""
import re
import html
from typing import Any, Dict, List, Union
from django.core.exceptions import ValidationError

class SecurityService:
    """Security service for input validation and output sanitization"""
    
    @staticmethod
    def validate_input(data: Any, field_name: str = "", max_length: int = None) -> Any:
        """
        Validate input data to prevent injection attacks
        
        Args:
            data: Input data to validate
            field_name: Name of the field being validated (for error messages)
            max_length: Maximum allowed length
            
        Returns:
            Validated data
            
        Raises:
            ValidationError: If validation fails
        """
        if data is None:
            return data
            
        if isinstance(data, str):
            # Check length
            if max_length and len(data) > max_length:
                raise ValidationError(f"Field {field_name} exceeds maximum length of {max_length}")
            
            # Basic XSS pattern detection
            xss_patterns = [
                r'<script[^>]*>.*?</script>',
                r'<[^>]*on\w+=[^>]*>',
                r'javascript:',
                r'vbscript:',
                r'expression\(',
                r'eval\(',
            ]
            
            for pattern in xss_patterns:
                if re.search(pattern, data, re.IGNORECASE):
                    raise ValidationError(f"Field {field_name} contains potentially malicious content")
                    
            return data
            
        elif isinstance(data, dict):
            validated_dict = {}
            for key, value in data.items():
                validated_dict[key] = SecurityService.validate_input(value, key, max_length)
            return validated_dict
            
        elif isinstance(data, list):
            return [SecurityService.validate_input(item, field_name, max_length) for item in data]
            
        else:
            return data
    
    @staticmethod
    def escape_output(data: Any) -> Any:
        """
        Escape output data to prevent XSS in rendered content
        
        Args:
            data: Data to escape
            
        Returns:
            Escaped data
        """
        if isinstance(data, str):
            return html.escape(data)
        elif isinstance(data, dict):
            return {k: SecurityService.escape_output(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [SecurityService.escape_output(item) for item in data]
        else:
            return data
    
    @staticmethod
    def sanitize_html_content(content: str) -> str:
        """
        Sanitize HTML content while preserving safe tags
        
        Args:
            content: HTML content to sanitize
            
        Returns:
            Sanitized HTML content
        """
        import bleach
        
        # Allow only safe HTML tags
        allowed_tags = ['p', 'br', 'strong', 'em', 'u', 'ol', 'ul', 'li', 'a']
        allowed_attributes = {'a': ['href', 'title']}
        
        return bleach.clean(content, tags=allowed_tags, attributes=allowed_attributes, strip=True)
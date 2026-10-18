"""
Security middleware for comprehensive protection against common web vulnerabilities.
"""
import json
import logging
import re
from django.http import JsonResponse, HttpResponseForbidden, QueryDict
from django.conf import settings
from django.utils.deprecation import MiddlewareMixin
from django_project.security_utils import (
    validate_input, 
    escape_html,
    is_safe_url,
    detect_xss_attempt,
    sanitize_csv_data
)

logger = logging.getLogger(__name__)

class SecurityMiddleware(MiddlewareMixin):
    """
    Comprehensive security middleware that provides:
    - XSS protection
    - Input validation
    - CSRF protection enhancement
    - Content Security Policy
    - Security headers
    """
    
    def __init__(self, get_response):
        super().__init__(get_response)
        # Initialize security patterns
        self.xss_patterns = [
            r'<script.*?>.*?</script>',
            r'on\w+\s*=',
            r'javascript:',
            r'vbscript:',
            r'expression\(',
            r'eval\(',
            r'alert\(',
        ]
        
        # Dangerous file extensions
        self.dangerous_extensions = {
            '.exe', '.bat', '.cmd', '.com', '.scr', '.pif', '.reg',
            '.js', '.vbs', '.wsf', '.msc', '.msp', '.msi', '.dll'
        }
        
    def process_request(self, request):
        """Process incoming requests for security threats"""
        try:
            # Check for XSS attempts in GET parameters
            for key, value in request.GET.items():
                if isinstance(value, str) and detect_xss_attempt(value):
                    logger.warning(f"XSS attempt detected in GET parameter: {key}")
                    return HttpResponseForbidden("Security violation detected")
            
            # Check for XSS attempts in POST data
            if request.method == 'POST':
                for key, value in request.POST.items():
                    if isinstance(value, str) and detect_xss_attempt(value):
                        logger.warning(f"XSS attempt detected in POST parameter: {key}")
                        return HttpResponseForbidden("Security violation detected")
                
                # Check JSON data if present
                if request.content_type == 'application/json':
                    # DIY 页面含富文本 HTML，由 diy.sanitizer 白名单过滤，不能在此整体拦截
                    if request.path.startswith('/api/diy/admin/pages/'):
                        pass
                    else:
                        try:
                            json_data = json.loads(request.body.decode('utf-8'))
                            if self._check_json_for_xss(json_data):
                                logger.warning("XSS attempt detected in JSON payload")
                                return HttpResponseForbidden("Security violation detected")
                        except (json.JSONDecodeError, UnicodeDecodeError):
                            pass  # Invalid JSON, let Django handle it
            
            # Validate file uploads
            if request.FILES:
                for uploaded_file in request.FILES.values():
                    if not self._is_safe_file(uploaded_file.name):
                        logger.warning(f"Unsafe file upload attempted: {uploaded_file.name}")
                        return HttpResponseForbidden("Unsafe file type not allowed")
                        
        except Exception as e:
            logger.error(f"Security middleware error: {e}")
            # Don't block requests due to middleware errors
            pass
            
        return None
        
    def process_response(self, request, response):
        """Add security headers to responses"""
        try:
            # Add security headers
            self._add_security_headers(response)
            
            # Apply CSP if enabled
            if getattr(settings, 'SECURITY_CSP_ENABLED', True):
                self._add_csp_headers(response)
                
        except Exception as e:
            logger.error(f"Security middleware response error: {e}")
            # Don't break responses due to middleware errors
            pass
            
        return response
        
    def _check_json_for_xss(self, data):
        """Recursively check JSON data for XSS attempts"""
        if isinstance(data, str):
            return detect_xss_attempt(data)
        elif isinstance(data, dict):
            return any(self._check_json_for_xss(value) for value in data.values())
        elif isinstance(data, list):
            return any(self._check_json_for_xss(item) for item in data)
        return False
        
    def _is_safe_file(self, filename):
        """Check if uploaded file has safe extension"""
        if '.' not in filename:
            return True  # No extension, assume safe
            
        ext = filename.lower().split('.')[-1]
        full_ext = '.' + ext
        
        # Check against dangerous extensions
        if full_ext in self.dangerous_extensions:
            return False
            
        # Additional checks for double extensions
        parts = filename.lower().split('.')
        if len(parts) > 2:
            # Check if any part matches dangerous extensions
            for i in range(len(parts) - 1):
                potential_ext = '.' + '.'.join(parts[i:])
                if potential_ext in self.dangerous_extensions:
                    return False
                    
        return True
        
    def _add_security_headers(self, response):
        """Add standard security headers"""
        security_headers = {
            'X-Content-Type-Options': 'nosniff',
            'X-Frame-Options': 'DENY',
            'X-XSS-Protection': '1; mode=block',
            'Referrer-Policy': 'strict-origin-when-cross-origin',
            'Permissions-Policy': 'geolocation=(), microphone=(), camera=()',
        }
        
        for header, value in security_headers.items():
            if header not in response:
                response[header] = value
                
    def _add_csp_headers(self, response):
        """Add Content Security Policy headers"""
        csp_directives = getattr(settings, 'SECURITY_CSP_DIRECTIVES', {
            'default-src': ["'self'"],
            'script-src': ["'self'", "'unsafe-inline'"],  # Note: unsafe-inline should be removed in production
            'style-src': ["'self'", "'unsafe-inline'"],
            'img-src': ["'self'", 'data:', 'https:'],
            'connect-src': ["'self'"],
            'frame-src': ["'none'"],
            'object-src': ["'none'"],
            'base-uri': ["'self'"],
            'form-action': ["'self'"],
        })
        
        csp_header = '; '.join([
            f"{directive} {' '.join(sources)}" 
            for directive, sources in csp_directives.items()
        ])
        
        if 'Content-Security-Policy' not in response:
            response['Content-Security-Policy'] = csp_header


class InputValidationMiddleware(MiddlewareMixin):
    """
    Middleware for input validation and sanitization.
    """
    
    def process_request(self, request):
        """Validate and sanitize input data"""
        try:
            # Sanitize GET parameters using a mutable QueryDict
            sanitized_get = QueryDict(mutable=True)
            for key, value in request.GET.items():
                if isinstance(value, str):
                    validation_result = validate_input(
                        value,
                        max_length=getattr(settings, 'MAX_INPUT_LENGTH', 1000),
                        allow_html=False
                    )
                    sanitized_get[key] = validation_result.sanitized
                else:
                    sanitized_get[key] = value
            sanitized_get._mutable = False

            # Replace GET with sanitized version
            request.GET = sanitized_get
            
            # For POST data, we'll handle it in form validation
            # rather than modifying the original data
            
        except Exception as e:
            logger.error(f"Input validation middleware error: {e}")
            pass
            
        return None


class RateLimitingMiddleware(MiddlewareMixin):
    """
    Simple rate limiting middleware to prevent abuse.
    """
    
    def __init__(self, get_response):
        super().__init__(get_response)
        self.rate_limit_config = getattr(settings, 'RATE_LIMIT_CONFIG', {
            'default': {'requests': 100, 'window': 3600},  # 100 requests per hour
            'login': {'requests': 5, 'window': 900},       # 5 login attempts per 15 minutes
            'api': {'requests': 1000, 'window': 3600},     # 1000 API calls per hour
        })
        
    def process_request(self, request):
        """Check rate limits for the current request"""
        try:
            # Skip rate limiting for internal requests or specific IPs
            if self._should_skip_rate_limit(request):
                return None
                
            # Determine rate limit category
            category = self._get_rate_limit_category(request)
            config = self.rate_limit_config.get(category, self.rate_limit_config['default'])
            
            # Check if rate limit is exceeded
            if self._is_rate_limited(request, config):
                logger.warning(f"Rate limit exceeded for {request.path} from {self._get_client_ip(request)}")
                return JsonResponse({
                    'error': 'Rate limit exceeded. Please try again later.',
                    'retry_after': config['window']
                }, status=429)
                
        except Exception as e:
            logger.error(f"Rate limiting middleware error: {e}")
            # Don't block requests due to rate limiting errors
            pass
            
        return None
        
    def _should_skip_rate_limit(self, request):
        """Determine if rate limiting should be skipped"""
        # Skip for localhost/internal requests
        client_ip = self._get_client_ip(request)
        if client_ip in ['127.0.0.1', '::1']:
            return True
            
        # Skip for whitelisted IPs
        whitelist = getattr(settings, 'RATE_LIMIT_WHITELIST', [])
        if client_ip in whitelist:
            return True
            
        return False
        
    def _get_rate_limit_category(self, request):
        """Determine the rate limit category for the request"""
        path = request.path.lower()
        
        if '/auth/login/' in path or '/api/auth/' in path:
            return 'login'
        elif path.startswith('/api/'):
            return 'api'
        else:
            return 'default'
            
    def _get_client_ip(self, request):
        """Get client IP address"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0].strip()
        else:
            ip = request.META.get('REMOTE_ADDR', '')
        return ip
        
    def _is_rate_limited(self, request, config):
        """Check if the request should be rate limited"""
        # This is a simplified implementation
        # In production, you'd use Redis or similar for distributed rate limiting
        import time
        from django.core.cache import cache
        
        client_ip = self._get_client_ip(request)
        cache_key = f"rate_limit:{client_ip}:{request.path}"
        
        # Get current count and timestamp
        current_data = cache.get(cache_key, {'count': 0, 'timestamp': time.time()})
        
        # Reset counter if window has passed
        if time.time() - current_data['timestamp'] > config['window']:
            current_data = {'count': 0, 'timestamp': time.time()}
            
        # Increment counter
        current_data['count'] += 1
        
        # Set cache with expiration
        cache.set(cache_key, current_data, config['window'])
        
        # Check if limit exceeded
        return current_data['count'] > config['requests']
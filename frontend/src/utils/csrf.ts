// CSRF Token utility functions
export const getCSRFToken = (): string | null => {
  // Try to get from meta tag first (Django standard)
  const metaTag = document.querySelector('meta[name=csrf-token]');
  if (metaTag) {
    return (metaTag as HTMLMetaElement).content;
  }
  
  // Try to get from cookie
  const cookies = document.cookie.split(';');
  for (const cookie of cookies) {
    const [name, value] = cookie.trim().split('=');
    if (name === 'csrftoken') {
      return decodeURIComponent(value);
    }
  }
  
  return null;
};

// Add CSRF token to headers if available
export const addCSRFTokenToHeaders = (headers: HeadersInit): HeadersInit => {
  const csrfToken = getCSRFToken();
  if (csrfToken) {
    return {
      ...headers,
      'X-CSRFToken': csrfToken,
    };
  }
  return headers;
};
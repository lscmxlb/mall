import React, { createContext, useContext, useState, useEffect } from 'react';
import { SECURITY_CONFIG } from '../config/securityConfig';

interface SecurityContextType {
  isSecure: boolean;
  securityLevel: 'low' | 'medium' | 'high';
  applySecurityPolicies: () => void;
  validateInput: (input: string, options?: any) => { isValid: boolean; sanitized: string; errors: string[] };
  escapeHtml: (str: string) => string;
}

const SecurityContext = createContext<SecurityContextType | undefined>(undefined);

export const SecurityProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [isSecure, setIsSecure] = useState(true);
  const [securityLevel, setSecurityLevel] = useState<'low' | 'medium' | 'high'>('high');

  // Apply security policies on mount
  useEffect(() => {
    applySecurityPolicies();
  }, []);

  const applySecurityPolicies = () => {
    // Apply CSP if enabled
    if (SECURITY_CONFIG.csp?.enabled) {
      applyContentSecurityPolicy();
    }

    // Apply XSS protection
    if (SECURITY_CONFIG.xssProtection?.enabled) {
      applyXSSProtection();
    }
    
    setIsSecure(true);
  };

  const applyContentSecurityPolicy = () => {
    const meta = document.createElement('meta');
    meta.httpEquiv = 'Content-Security-Policy';
    meta.content = generateCSPHeader();
    document.head.appendChild(meta);
  };

  const generateCSPHeader = (): string => {
    const directives = SECURITY_CONFIG.csp?.directives || {};
    return Object.entries(directives)
      .map(([directive, sources]) => `${directive} ${sources.join(' ')}`)
      .join('; ');
  };

  const applyXSSProtection = () => {
    // Add X-XSS-Protection header via meta tag
    const meta = document.createElement('meta');
    meta.httpEquiv = 'X-XSS-Protection';
    meta.content = '1; mode=block';
    document.head.appendChild(meta);
  };

  const validateInput = (input: string, options: any = {}): { isValid: boolean; sanitized: string; errors: string[] } => {
    const errors: string[] = [];
    let sanitized = input;

    // Required validation
    if (options.required && (!input || input.trim() === '')) {
      errors.push('此字段为必填项');
    }

    // Length validation
    if (options.maxLength && input.length > options.maxLength) {
      errors.push(`输入长度超过限制 ${options.maxLength} 字符`);
    }

    // HTML validation
    if (!options.allowHtml && /<[a-z][\s\S]*>/i.test(input)) {
      errors.push('输入包含不允许的HTML标签');
      sanitized = escapeHtml(input);
    }

    // Pattern validation
    if (options.pattern && !options.pattern.test(input)) {
      errors.push('输入格式不符合要求');
    }

    return {
      isValid: errors.length === 0,
      sanitized,
      errors
    };
  };

  const escapeHtml = (str: string): string => {
    if (typeof str !== 'string') {
      return String(str);
    }
    
    const escapeMap: Record<string, string> = {
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      '"': '&quot;',
      "'": '&#x27;',
      '/': '&#x2F;',
      '`': '&#x60;',
      '=': '&#x3D;'
    };
    
    return str.replace(/[&<>"'`=/]/g, (s) => escapeMap[s]);
  };

  const value: SecurityContextType = {
    isSecure,
    securityLevel,
    applySecurityPolicies,
    validateInput,
    escapeHtml
  };

  return (
    <SecurityContext.Provider value={value}>
      {children}
    </SecurityContext.Provider>
  );
};

export const useSecurity = (): SecurityContextType => {
  const context = useContext(SecurityContext);
  if (context === undefined) {
    throw new Error('useSecurity must be used within a SecurityProvider');
  }
  return context;
};
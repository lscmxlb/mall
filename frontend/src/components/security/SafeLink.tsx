import React from 'react';
import { escapeHtml } from '@/utils/securityUtils';

interface SafeLinkProps {
  href: string;
  children: React.ReactNode;
  className?: string;
  target?: string;
  rel?: string;
}

export const SafeLink: React.FC<SafeLinkProps> = ({ 
  href, 
  children, 
  className, 
  target = '_blank',
  rel = 'noopener noreferrer'
}) => {
  // 验证URL安全性
  const isSafeUrl = (url: string): boolean => {
    try {
      // 允许相对路径和绝对路径
      if (url.startsWith('/') || url.startsWith('#') || url.startsWith('?')) {
        return true;
      }
      
      const parsedUrl = new URL(url, window.location.href);
      return ['http:', 'https:'].includes(parsedUrl.protocol);
    } catch {
      return false;
    }
  };

  if (!isSafeUrl(href)) {
    return <span className={className}>{children}</span>;
  }

  return (
    <a 
      href={href} 
      className={className}
      target={target}
      rel={rel}
    >
      {children}
    </a>
  );
};
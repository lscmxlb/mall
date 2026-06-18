import React from 'react';
import { escapeHtml } from '@/utils/securityUtils';

interface SafeTextProps {
  children: string | number | null | undefined;
  className?: string;
}

export const SafeText: React.FC<SafeTextProps> = ({ children, className }) => {
  const safeContent = escapeHtml(String(children ?? ''));
  return <span className={className} dangerouslySetInnerHTML={{ __html: safeContent }} />;
};
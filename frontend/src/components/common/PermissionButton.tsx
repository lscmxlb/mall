import React from 'react';
import { Button, ButtonProps } from 'antd';
import { hasPermission } from '../../utils/permissions';

interface PermissionButtonProps extends ButtonProps {
  permission: string;
  fallback?: React.ReactNode;
}

const PermissionButton: React.FC<PermissionButtonProps> = ({ 
  permission, 
  fallback = null,
  children,
  ...props 
}) => {
  const hasPerm = hasPermission(permission);
  
  if (!hasPerm) {
    return fallback ? <>{fallback}</> : null;
  }
  
  return <Button {...props}>{children}</Button>;
};

export default PermissionButton;
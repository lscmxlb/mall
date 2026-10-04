import React from 'react';
import { Navigate } from 'react-router-dom';
import { CONSOLE_TOKEN_KEY } from '../services/consoleApi';

const PrivateConsoleRoute: React.FC<{ children: React.ReactNode }> = ({ children }) =>
  localStorage.getItem(CONSOLE_TOKEN_KEY) ? <>{children}</> : <Navigate to="/platform/login" replace />;

export default PrivateConsoleRoute;

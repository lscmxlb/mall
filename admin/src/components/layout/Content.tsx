import React from 'react';
import { Outlet } from 'react-router-dom';

const AppContent: React.FC = () => {
  return (
    <div style={{ padding: 24, minHeight: '100vh' }}>
      <Outlet />
    </div>
  );
};

export default AppContent;
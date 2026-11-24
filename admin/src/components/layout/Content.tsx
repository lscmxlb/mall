import React from 'react';
import { Outlet } from 'react-router-dom';

const AppContent: React.FC = () => {
  return (
    <div className="admin-page">
      <Outlet />
    </div>
  );
};

export default AppContent;

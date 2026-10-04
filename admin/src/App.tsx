import React from 'react';
import { SecurityProvider } from './contexts/SecurityContext';
import { AppRouter } from './router';

function App() {
  return (
    <SecurityProvider>
      <AppRouter />
    </SecurityProvider>
  );
}

export default App;
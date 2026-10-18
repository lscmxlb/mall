import { SecurityProvider } from './contexts/SecurityContext';
import { I18nProvider } from './i18n';
import { AppRouter } from './router';

function App() {
  return (
    <I18nProvider>
      <SecurityProvider>
        <AppRouter />
      </SecurityProvider>
    </I18nProvider>
  );
}

export default App;
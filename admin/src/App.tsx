import { SecurityProvider } from './contexts/SecurityContext';
import { I18nProvider } from './i18n';
import { AppRouter } from './router';
import AppTheme from './theme/AppTheme';

function App() {
  return (
    <I18nProvider>
      <SecurityProvider>
        <AppTheme>
          <AppRouter />
        </AppTheme>
      </SecurityProvider>
    </I18nProvider>
  );
}

export default App;

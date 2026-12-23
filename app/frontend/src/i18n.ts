import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';
import grnEn from './features/goods-receipt/locales/en.json';
import grnVi from './features/goods-receipt/locales/vi.json';

void i18n.use(initReactI18next).init({
  resources: {
    vi: { grn: grnVi },
    en: { grn: grnEn },
  },
  lng: 'vi',
  fallbackLng: 'en',
  interpolation: {
    escapeValue: false,
  },
});

export default i18n;

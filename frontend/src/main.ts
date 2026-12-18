import '@fontsource-variable/archivo/wdth.css';
import '@fontsource-variable/roboto-flex/wdth.css';
import '@fontsource-variable/source-serif-4/index.css';
import '@fontsource-variable/source-serif-4/wght-italic.css';
import './styles.css';

import { createApp } from 'vue';

import App from './App.vue';
import { currentLocale, i18n } from './i18n';
import { router } from './router';

document.documentElement.lang = currentLocale();
createApp(App).use(i18n).use(router).mount('#app');

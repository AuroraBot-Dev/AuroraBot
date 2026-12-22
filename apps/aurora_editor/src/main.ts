import { createApp } from 'vue';

import { createPinia } from 'pinia';

import App from './App.vue';

import './style.css';
import '@xyflow/vue/style.css';
import './assembly/board.css';
import './shell/workspace.css';

createApp(App).use(createPinia()).mount('#app');

import 'core-js/stable';

import { createApp, watchEffect } from 'vue';
import { msg, locale, documentLanguage, isRtl, rtlLocales } from './i18n';
import App from './App.vue';
const app = createApp( App );

// == Configurations ==
app.config.globalProperties.$config = staticConfig;

// == Imports ==
import { createRouter, createWebHistory } from 'vue-router';

import { createVuetify } from 'vuetify';
import * as components from 'vuetify/components';
import * as directives from 'vuetify/directives';
import { aliases, md } from 'vuetify/iconsets/md';
import 'vuetify/styles';
import './fonts/material-icons.css';
const vuetify = createVuetify( {
	components,
	directives,
	locale: { locale: locale.value, rtl: rtlLocales },
	defaults: {
		VBtn: {
			style: 'text-transform: uppercase; letter-spacing: 0.0892857143em; font-size: 0.875rem; font-weight: 500;'
		},
		// Outline textareas on all four sides so their edges are visible.
		VTextarea: {
			variant: 'outlined'
		}
	},
	icons: {
		defaultSet: 'md',
		aliases,
		sets: { md }
	},
	theme: {
		defaultTheme: 'light',
		themes: {
			light: {
				colors: {
					primary: '#1976D2'
				}
			}
		}
	}
} );
app.use( vuetify );
watchEffect( () => {
	vuetify.locale.current.value = locale.value;
	document.documentElement.lang = documentLanguage( locale.value );
	document.documentElement.dir = isRtl( locale.value ) ? 'rtl' : 'ltr';
} );

// == I18N ==
app.mixin( {
	methods: {
		msg
	}
} );

// == Routing ==
import Index from './pages/Index.vue';
import Result from './pages/Result.vue';
import LegacyBridge from './pages/LegacyBridge.vue';
import PageNotFound from './pages/PageNotFound.vue';

const routes = [
	{ path: '/', component: Index },
	{ path: '/result/:taskName/:taskId', component: Result },
	{ path: '/result.php', component: LegacyBridge },
	{ path: '/:pathMatch(.*)*', component: PageNotFound }
];

const router = createRouter( {
	history: createWebHistory( staticConfig.publicPath ),
	routes: routes
} );
app.use( router );

window.app = app.mount( '#app' );

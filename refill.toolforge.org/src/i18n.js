import Banana from 'banana-i18n';
import Cookies from 'js-cookie';
import { ref } from 'vue';

const cookieName = 'TsIntuition_userlang';
const defaultLanguage = 'en';
const messages = require.context( '../../messages', false, /\.json$/ );
const languages = messages.keys().map( ( key ) => key.slice( 2, -5 ) ).filter( ( code ) => code !== 'qqq' ).sort();
const languageNames = new Intl.DisplayNames( [ 'en' ], { type: 'language' } );
const specialNames = {
	anp: 'Angika',
	diq: 'Zaza',
	io: 'Ido',
	ksh: 'Colognian',
	'roa-tara': 'Tarantino',
	sat: 'Santali',
	scn: 'Sicilian',
	sco: 'Scots',
	sje: 'Pite Sami',
	'sh-latn': 'Serbo-Croatian (Latin)',
	'skr-arab': 'Saraiki (Arabic)',
	'sr-ec': 'Serbian (Cyrillic)',
	'sr-el': 'Serbian (Latin)',
	tcy: 'Tulu'
};

export const languageOptions = languages.map( ( code ) => ( {
	title: `${ code } - ${ specialNames[ code ] || languageNames.of( code ) }`,
	value: code
} ) );

export function getLanguage() {
	const cookie = Cookies.get( cookieName );
	const language = cookie && cookie.toLowerCase();
	const parts = ( language || '' ).split( '-' );
	while ( parts.length ) {
		const candidate = parts.join( '-' );
		if ( languages.includes( candidate ) ) {
			return candidate;
		}
		parts.pop();
	}
	return defaultLanguage;
}

export const locale = ref( getLanguage() );
const languageTags = { 'sr-ec': 'sr-Cyrl', 'sr-el': 'sr-Latn' };
export const documentLanguage = ( language ) => languageTags[ language ] || language;
export const isRtl = ( language ) => /^(ar|fa|he|ps|ur|yi|dv|sd|ug|ckb|mzn|pnb|bgn|lrc|glk|azb)$|-arab$/.test( language );
export const rtlLocales = Object.fromEntries( languages.map( ( language ) => [ language, isRtl( language ) ] ) );
const banana = new Banana( locale.value );
messages.keys().forEach( ( key ) => {
	const code = key.slice( 2, -5 );
	if ( code !== 'qqq' ) {
		banana.load( messages( key ), code );
	}
} );

export function setLanguage( language ) {
	if ( !languages.includes( language ) ) {
		throw new Error( 'Unsupported interface language' );
	}
	Cookies.set( cookieName, language, { expires: 365, sameSite: 'Lax' } );
	if ( Cookies.get( cookieName ) !== language ) {
		throw new Error( 'Could not save interface language cookie' );
	}
	locale.value = language;
}

export function msg( ...args ) {
	if ( banana.locale !== locale.value ) {
		banana.setLocale( locale.value );
	}
	return banana.i18n( ...args );
}

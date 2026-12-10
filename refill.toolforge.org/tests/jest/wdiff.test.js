'use strict';

const { WikEdDiff } = require( '../../libs/wdiff.js' );

beforeAll( () => {
	global.document = { getElementById: () => ( {} ) };
	global.window = {};
} );

afterAll( () => {
	delete global.document;
	delete global.window;
} );

function renderDiff( inputWikitext, markedWikitext ) {
	const diff = new WikEdDiff();
	const html = diff.diff( inputWikitext, markedWikitext );
	return { html, fragments: diff.fragments };
}

test( 'renders consecutive errors in separate references', () => {
	const inputWikitext = '<ref>https://a</ref>\n<ref>https://b</ref>';
	const markedWikitext = '<ref>RFLe0LFRhttps://a</ref>\n<ref>RFLe1LFRhttps://b</ref>';
	const { html, fragments } = renderDiff( inputWikitext, markedWikitext );

	expect( html ).toContain( 'class="wikEdRefillError" data-id="0"' );
	expect( html ).toContain( 'class="wikEdRefillError" data-id="1"' );
	expect( html ).not.toMatch( /RFLe\d+LFR/ );
	expect( fragments.filter( ( fragment ) => [ '=', '+', 'r' ].includes( fragment.type ) )
		.map( ( fragment ) => fragment.text ).join( '' ) ).toBe( markedWikitext );
} );

test( 'leaves existing marker-like wikitext unchanged', () => {
	const inputWikitext = 'keep RFLc7LFR original';
	const markedWikitext = 'keep RFLc7LFR original plus RFLe1LFR error';
	const { html } = renderDiff( inputWikitext, markedWikitext );

	expect( html ).toContain( 'keep RFLc7LFR original' );
	expect( html ).toContain( 'class="wikEdRefillError" data-id="1"' );
	expect( html ).not.toContain( 'class="wikEdRefillChange" data-id="7"' );
} );

test( 'preserves inserted text around adjacent change and error markers', () => {
	const inputWikitext = 'abc';
	const markedWikitext = 'prefix RFLc0LFRRFLe12LFRsuffix';
	const { html, fragments } = renderDiff( inputWikitext, markedWikitext );

	expect( html ).toContain( 'class="wikEdRefillChange" data-id="0"' );
	expect( html ).toContain( 'class="wikEdRefillError" data-id="12"' );
	expect( html ).not.toMatch( /RFL[ce]\d+LFR/ );
	expect( fragments.filter( ( fragment ) => [ '=', '+', 'r' ].includes( fragment.type ) )
		.map( ( fragment ) => fragment.text ).join( '' ) ).toBe( markedWikitext );
} );

// In Unicode mode, this range matches only unpaired UTF-16 surrogates.
const loneSurrogate = /[\uD800-\uDFFF]/u;

test( 'diff highlights complete graphemes', () => {
	for ( const [ before, after ] of [
		[ '😀', '😃' ],
		[ '𠮷', '𠮶' ],
		[ '👩‍🔬', '👩‍🚀' ],
		[ '🇯🇵', '🇯🇲' ],
		[ 'e\u0301', 'e\u0300' ]
	] ) {
		const html = new WikEdDiff().diff( 'Start ' + before + ' end', 'Start ' + after + ' end' );
		expect( html ).not.toMatch( loneSurrogate );
		expect( html ).toContain( '>' + before + '</span>' );
		expect( html ).toContain( '>' + after + '</span>' );
	}
} );

test( 'clipping keeps surrogate pairs intact at both ends', () => {
	for ( const [ left, right, leading ] of [ [ 1300, 498, true ], [ 498, 1300, false ] ] ) {
		const text = 'a'.repeat( left ) + '𠮷' + 'b'.repeat( right );
		const before = leading ? text + ' OLD' : 'OLD ' + text;
		const after = leading ? text + ' NEW' : 'NEW ' + text;
		const html = new WikEdDiff().diff( before, after );
		expect( html ).toContain( 'wikEdDiffOmittedChars' );
		expect( html ).not.toMatch( loneSurrogate );
	}
} );

test( 'long moved-block tooltips use safe clipping offsets', () => {
	const text = 'a'.repeat( 376 ) + '😀' + 'b'.repeat( 400 );
	const html = new WikEdDiff().htmlCustomize( '<span title="{title}"></span>', 1, text );
	expect( html ).toContain( '[...]' );
	expect( html ).not.toMatch( loneSurrogate );
} );

test( 'moved block and mark attributes remain distinct', () => {
	const diff = new WikEdDiff();
	const tokens = [ 'blockStart', 'blockColoredStart', 'markLeft', 'markLeftColored', 'markRight', 'markRightColored' ];
	for ( const token of tokens ) {
		const html = diff.htmlCustomize( diff.config.htmlCode[ token ], 7, 'Moved text' );
		expect( html ).toMatch( /" title="[^"]*" id="wikEdDiff(?:Block|Mark)7" onmouseover="/ );
		expect( html ).not.toContain( 'wikEdDiffBlock wikEdDiffBlock ' );
	}
} );

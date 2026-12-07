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

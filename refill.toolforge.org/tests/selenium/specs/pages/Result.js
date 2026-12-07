async function mockResult() {
	const inputWikitext = '<ref>Example</ref>';
	const stream = await browser.mock( '**/statusStream/fixWikipage/*' );
	stream.respond( [
		{
			state: 'SUCCESS',
			info: {
				changes: [],
				errors: [],
				origWikicode: inputWikitext,
				wikicode: inputWikitext,
				markedWikicode: inputWikitext,
				transforms: {}
			}
		},
		{ flag: 'END' }
	], {
		fetchResponse: false,
		headers: { 'content-type': 'application/json', 'access-control-allow-origin': '*' }
	} );
	return stream;
}

describe( 'Result page', () => {
	it( 'renders the translated no-difference message as text', async () => {
		const stream = await mockResult();
		try {
			await browser.url( '/' );
			await browser.execute( () => {
				const mixin = window.app.$.appContext.mixins.find( ( item ) => item.methods && item.methods.msg );
				const original = mixin.methods.msg;
				mixin.methods.msg = function ( ...args ) {
					return args[ 0 ] === 'result-no-difference' ? '<Sin diferencias> & listo' : original.apply( this, args );
				};
				window.app.$router.push( '/result/fixWikipage/test-id' );
			} );
			await expect( $( '.wikEdDiffNoChange' ) ).toHaveText( '<Sin diferencias> & listo' );

			await browser.url( '/result/fixWikipage/test-id' );
			await expect( $( '.wikEdDiffNoChange' ) ).toHaveText( '(No difference)' );
		} finally {
			await stream.restore();
		}
	} );
} );

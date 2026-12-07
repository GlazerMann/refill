describe( 'Page submission errors', () => {
	it( 'shows a useful message for failed API requests', async () => {
		await browser.url( '/' );
		await browser.setCookies( { name: 'TsIntuition_userlang', value: 'en' } );
		const request = await browser.mock( '**/fixWikipage', { method: 'post' } );
		const cases = [
			{ body: '<html>Not found</html>', statusCode: 404, expected: 'Could not submit the page. Check the API endpoint and try again.' },
			{ body: { message: 'Page name is required.' }, statusCode: 400, expected: 'Page name is required.' },
			{ body: { message: '  ' }, statusCode: 500, expected: 'Could not submit the page. Check the API endpoint and try again.' },
			{ networkError: true, expected: 'Could not submit the page. Check the API endpoint and try again.' }
		];

		for ( const testCase of cases ) {
			await browser.url( '/' );
			if ( testCase.networkError ) {
				request.abort( 'Failed' );
			} else {
				request.respond( testCase.body, {
					statusCode: testCase.statusCode,
					headers: { 'access-control-allow-origin': '*' }
				} );
			}
			await $( '#page-input' ).setValue( 'Test' );
			await $( '#submit-btn' ).click();
			await expect( $( '.v-snackbar__content' ) ).toHaveText( testCase.expected );
		}
		await request.restore();
	} );
} );

describe( 'Page submission errors', () => {
	it( 'shows a useful message for failed API requests', async () => {
		await browser.url( '/' );
		await browser.setCookies( { name: 'TsIntuition_userlang', value: 'en' } );
		// The API is cross-origin in CI, so the browser sends a preflight before each POST.
		const preflight = await browser.mock( '**/fixWikipage', { method: 'options' } );
		preflight.respond( '', {
			statusCode: 204,
			fetchResponse: false,
			headers: {
				'access-control-allow-origin': '*',
				'access-control-allow-methods': 'POST',
				'access-control-allow-headers': 'content-type'
			}
		} );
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
				request.abort();
			} else {
				request.respond( testCase.body, {
					statusCode: testCase.statusCode,
					fetchResponse: false,
					headers: { 'access-control-allow-origin': '*' }
				} );
			}
			await $( '#page-input' ).setValue( 'Test' );
			await $( '#submit-btn' ).click();
			await expect( $( '.v-snackbar__content' ) ).toHaveText( testCase.expected );
		}
		await request.restore();
		await preflight.restore();
	} );
} );

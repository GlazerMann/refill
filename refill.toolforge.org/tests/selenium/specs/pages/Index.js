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

		describe( 'Wiki settings', () => {
			it( 'restores code and family independently after leaving the form', async () => {
				await browser.url( '/' );
				await browser.execute( () => {
					localStorage.removeItem( 'refill-code' );
					localStorage.removeItem( 'refill-family' );
				} );
				await browser.refresh();
				await expect( $( '#code-input' ) ).toHaveValue( 'en' );
				await expect( $( '#fam-input' ) ).toHaveValue( 'wikipedia' );

				await $( '#code-input' ).click();
				await browser.keys( [ 'Control', 'a' ] );
				await $( '#code-input' ).addValue( 'fr' );
				await browser.url( '/not-found' );
				await browser.url( '/' );
				await expect( $( '#code-input' ) ).toHaveValue( 'fr' );
				await expect( $( '#fam-input' ) ).toHaveValue( 'wikipedia' );

				await $( '#fam-input' ).click();
				await browser.keys( [ 'Control', 'a' ] );
				await $( '#fam-input' ).addValue( 'wiktionary' );
				await browser.refresh();
				await expect( $( '#code-input' ) ).toHaveValue( 'fr' );
				await expect( $( '#fam-input' ) ).toHaveValue( 'wiktionary' );

				await $( '#code-input' ).click();
				await browser.keys( [ 'Control', 'a' ] );
				await browser.keys( 'Backspace' );
				await browser.refresh();
				await expect( $( '#code-input' ) ).toHaveValue( '' );
				await expect( $( '#fam-input' ) ).toHaveValue( 'wiktionary' );
			} );

			it( 'reports storage errors without preventing editing', async () => {
				await browser.url( '/' );
				await browser.setCookies( { name: 'TsIntuition_userlang', value: 'en' } );
				await browser.refresh();
				await browser.execute( () => {
					Storage.prototype.setItem = () => {
						throw new Error( 'Storage unavailable' );
					};
				} );
				await $( '#code-input' ).click();
				await browser.keys( [ 'Control', 'a' ] );
				await $( '#code-input' ).addValue( 'de' );
				await expect( $( '#code-input' ) ).toHaveValue( 'de' );
				await expect( $( '.v-snackbar__content' ) ).toHaveText( 'Could not save or load your wiki settings in browser storage.' );
			} );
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

describe( 'Narrow page form', () => {
	it( 'fits the viewport, keeps the submit button visible, and allows zoom', async () => {
		const window = await browser.getWindowSize();
		try {
			await browser.setWindowSize( 375, 800 );
			await browser.url( '/' );
			await $( '#page-input' ).waitForDisplayed();
			await expect( $( '#submit-btn' ) ).toBeDisplayed();
			const viewport = await $( 'meta[name="viewport"]' ).getAttribute( 'content' );
			await expect( viewport ).toContain( 'width=device-width' );
			await expect( viewport ).not.toMatch( /maximum-scale|user-scalable\s*=\s*no/i );
			const geometry = await browser.execute( () => {
				const title = document.querySelector( '#page-input' ).getBoundingClientRect();
				const code = document.querySelector( '#code-input' ).getBoundingClientRect();
				const submit = document.querySelector( '#submit-btn' ).getBoundingClientRect();
				return {
					titleAboveCode: title.bottom <= code.top,
					buttonFits: submit.left >= 0 && submit.right <= document.documentElement.clientWidth,
					pageFits: document.documentElement.scrollWidth <= document.documentElement.clientWidth
				};
			} );
			await expect( geometry ).toEqual( { titleAboveCode: true, buttonFits: true, pageFits: true } );
		} finally {
			await browser.setWindowSize( window.width, window.height );
		}
	} );
} );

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

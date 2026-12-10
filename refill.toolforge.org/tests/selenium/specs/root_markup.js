describe( 'Application root markup', () => {
	it( 'mounts the application under a unique root ID', async () => {
		await browser.url( '/' );
		await $( 'h2.tagline' ).waitForDisplayed();
		await expect( $$( '[id="app"]' ) ).toBeElementsArrayOfSize( 1 );
	} );
} );

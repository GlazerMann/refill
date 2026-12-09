describe( 'Interface locale changes', () => {
	afterEach( async () => {
		await browser.deleteCookies( 'TsIntuition_userlang' );
	} );

	it( 'uses distinct document language tags for Serbian script variants', async () => {
		await browser.url( '/' );
		for ( const [ cookie, lang ] of [ [ 'sr-ec', 'sr-Cyrl' ], [ 'sr-el', 'sr-Latn' ] ] ) {
			await browser.setCookies( { name: 'TsIntuition_userlang', value: cookie } );
			await browser.refresh();
			await expect( $( 'html' ) ).toHaveAttribute( 'lang', lang );
			await expect( $( 'html' ) ).toHaveAttribute( 'dir', 'ltr' );
		}
	} );

	it( 'updates document and Vuetify direction when the user chooses a language', async () => {
		await browser.url( '/' );
		await browser.setCookies( { name: 'TsIntuition_userlang', value: 'en' } );
		await browser.refresh();
		await $( '#preferences-btn' ).click();
		await $( '.v-select:has(#interface-language-select) .v-select__selection-text' ).waitForDisplayed();
		await $( '.v-select:has(#interface-language-select)' ).click();
		const options = await $( '[role="listbox"]' );
		await options.waitForDisplayed();
		// Vuetify scrolls the open menu to the selected language, so keep
		// scrolling to the top until the virtual list renders Arabic.
		const arabic = $( '//*[@role="option" and contains(., "ar - Arabic")]' );
		await browser.waitUntil( async () => {
			await browser.execute( ( list ) => {
				list.scrollTop = 0;
			}, options );
			return arabic.isExisting();
		} );
		await arabic.click();
		await $( '#save-preferences-btn' ).click();

		await expect( $( 'html' ) ).toHaveAttribute( 'dir', 'rtl' );
		await expect( $( 'html' ) ).toHaveAttribute( 'lang', 'ar' );
		const direction = await browser.execute( () => getComputedStyle( document.querySelector( '.v-application' ) ).direction );
		await expect( direction ).toBe( 'rtl' );
	} );
} );

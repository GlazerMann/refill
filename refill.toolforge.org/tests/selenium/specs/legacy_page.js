describe( 'Legacy page', function () {
	this.timeout( 180000 );

	beforeEach( async () => {
		await browser.url( '/result.php?page=Main_Page&defaults=y&nowatch=y&wiki=en&_=' + Date.now() );
	} );

	it( 'redirects to results page and gets success message', async () => {
		// wait for navigation to result page
		await browser.waitUntil( async () => ( await browser.getUrl() ).includes( '/result/' ), { timeoutMsg: 'expected to navigate to result page' } );

		// wait for the progress wrapper to contain Success
		const progress = await $( '.progress-wrapper' );
		await progress.waitForExist();
		await expect( progress ).toHaveText( expect.stringContaining( 'Success' ), { wait: 120000 } );

		// assert that enwiki's Main Page wikitext was read correctly
		const resultWrapper = await $( '[name="wpTextbox1"' );
		await resultWrapper.waitForExist();
		await expect( resultWrapper ).toHaveValue( expect.stringContaining( 'Main page of the English Wikipedia' ) );
	} );

	it( 'no Webpack runtime errors', async () => {
		const runtimeError = await $( '#webpack-dev-server-client-overlay' );
		await expect( runtimeError ).not.toBeExisting();
	} );
} );

describe( 'Legacy page with many references', function () {
	this.timeout( 180000 );

	it( 'finishes processing the Asian Games page', async () => {
		await browser.url( '/result.php?page=Chronological_summary_of_the_2026_Asian_Games&defaults=y&nowatch=y&wiki=en' );
		await browser.waitUntil( async () => ( await browser.getUrl() ).includes( '/result/fixWikipage/' ) );
		await expect( $( '.progress-wrapper' ) ).toHaveText( 'Success', { wait: 120000 } );
		await expect( $( '#result-wikicode' ) ).toHaveValue( expect.stringContaining( 'Asian Games' ) );
		await expect( $( '.icon-wrapper .v-progress-circular' ) ).not.toBeExisting();
	} );
} );

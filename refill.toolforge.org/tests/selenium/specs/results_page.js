// opens the homepage, submits the given wikicode, and waits for the result page to load
async function submitWikicode( wikicode ) {
	await browser.url( '/?_=' + Date.now() );

	// open the custom wikicode textarea
	const toggle = await $( '#toggle-wikicode' );
	await toggle.waitForExist();
	await toggle.click();

	// wait for the textarea produced by v-textarea (Vuetify may render it asynchronously)
	const ta = await $( 'textarea' );
	await ta.waitForExist();
	// ensure it's focused and set the value
	await ta.click();
	await ta.setValue( wikicode );

	// submit
	const submit = await $( '#submit-btn' );
	await submit.waitForExist();
	await submit.click();

	// wait for navigation to result page
	await browser.waitUntil( async () => ( await browser.getUrl() ).includes( '/result/' ), { timeoutMsg: 'expected to navigate to result page' } );
}

describe( 'Results page with a citation that was expanded (green pencil icon)', function () {
	this.timeout( 180000 );

	beforeEach( async () => {
		const sample =
`Testing 123.<ref>https://example.com/</ref>

== References ==
{{Reflist}}
`;
		await submitWikicode( sample );
		const progress = await $( '.progress-wrapper' );
		await expect( progress ).toHaveText( expect.stringContaining( 'Success' ), { wait: 120000 } );
	} );

	it( 'no Webpack runtime errors', async () => {
		const runtimeError = await $( '#webpack-dev-server-client-overlay' );
		await expect( runtimeError ).not.toBeExisting();
	} );

	it( 'submits to the local backend', async () => {
		const requests = await browser.execute( () => performance.getEntriesByType( 'resource' ).map( ( entry ) => entry.name ) );
		await expect( requests ).toContain( 'http://localhost:5000/fixWikipage' );
	} );

	it( 'shows success message', async () => {
		const progress = await $( '.progress-wrapper' );
		await progress.waitForExist();
		await expect( progress ).toHaveText( expect.stringContaining( 'Success' ) );
	} );

	it( 'produces a diff with WikEdDiff', async () => {
		const diffInserts = await $$( '.wikEdDiffInsert' );
		await expect( diffInserts.length ).toBeGreaterThan( 0 );
	} );

	it( "make sure there's a target URL", async () => {
		// this is a regression test. the absence of a target URL will cause the "Preview / Save" button to be gray and disabled
		$( '#show-task-info-btn' ).click();
		const targetUrl = await $( '#target-url' );
		await targetUrl.waitForExist();
		await expect( targetUrl ).toHaveText( expect.stringContaining( 'http' ) );
	} );

	it( 'clicking the pencil icon opens ChangeDetails.vue modal', async () => {
		const pencilIcon = await $( '.wikEdRefillChange' );
		await pencilIcon.waitForExist();
		await pencilIcon.click();

		const modal = await $( '#change-details' );
		await modal.waitForExist();
		await expect( modal ).toBeExisting();
	} );
} );

describe( 'Results page with a citation that couldn\'t be expanded (red pencil icon)', function () {
	this.timeout( 180000 );

	beforeEach( async () => {
		// .invalid is a reserved TLD that never resolves, so this fails deterministically
		await submitWikicode( '<ref>https://example.invalid/nope</ref>' );
	} );

	it( 'clicking the red pencil icon opens ErrorDetails.vue modal', async () => {
		// the pencil only appears once the API has responded
		const pencilIcon = await $( '.wikEdRefillError' );
		await pencilIcon.waitForExist( { timeout: 120000 } );
		await pencilIcon.click();

		const modal = await $( '#error-details' );
		await modal.waitForExist();
		await expect( modal ).toBeDisplayed();
	} );
} );

describe( 'Results page task failures', () => {
	it( 'shows actionable redirect and unexpected error messages', async () => {
		const stream = await browser.mock( '**/statusStream/fixWikipage/*' );
		const cases = [
			{
				info: { error: { code: 'redirect', type: 'IsRedirectPageError' } },
				description: 'This page is a redirect. Enter the destination page instead.'
			},
			{
				info: { error: { code: 'missing-page', type: 'NoPageError' } },
				description: 'This page does not exist. Check the page name, language code, and wiki family.'
			},
			{
				info: { error: { code: 'unexpected', type: 'ValueError' } },
				description: 'The task failed with ValueError. Please report this problem and include task ID test-id.'
			},
			{
				info: {},
				description: 'The task failed without error details. Please report this problem and include task ID test-id.'
			}
		];

		for ( const testCase of cases ) {
			stream.respond(
				[ { state: 'FAILURE', info: testCase.info }, { flag: 'END' } ],
				{ headers: { 'content-type': 'application/json', 'access-control-allow-origin': '*' } }
			);
			await browser.url( '/result/fixWikipage/test-id' );
			await expect( $( '.progress-description' ) ).toHaveText( testCase.description );
		}
		await stream.restore();
	} );
} );

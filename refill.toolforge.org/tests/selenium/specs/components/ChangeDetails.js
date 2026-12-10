async function mockResultWithOneChange() {
	const inputWikitext = '<ref>https://example.org</ref>';
	const newCitation = '{{Cite web|url=https://example.org|title=Example}}';
	const stream = await browser.mock( '**/statusStream/fixWikipage/*' );
	stream.respond( [
		{
			state: 'SUCCESS',
			info: {
				changes: [ { old: 'https://example.org', new: newCitation, meta: { type: 'webpage' } } ],
				errors: [],
				origWikicode: inputWikitext,
				wikicode: '<ref>' + newCitation + '</ref>',
				markedWikicode: '<ref>RFLc0LFR' + newCitation + '</ref>',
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

async function openChangeDetails() {
	const pencilIcon = await $( '.wikEdRefillChange' );
	await pencilIcon.waitForExist();
	await pencilIcon.click();
	const intro = await $( '#change-details .v-card-text' );
	await intro.waitForExist();
	return intro;
}

describe( 'ChangeDetails', () => {
	it( 'links "reporting the issue" in the intro to the bug tracker', async () => {
		const stream = await mockResultWithOneChange();
		try {
			await browser.url( '/result/fixWikipage/test-id' );
			const intro = await openChangeDetails();
			await expect( intro ).toHaveText( expect.stringContaining( 'Did the tool suggest a faulty change? Please include the following information when reporting the issue:' ) );
			const link = await intro.$( 'a' );
			await expect( link ).toHaveText( 'reporting the issue' );
			await expect( link ).toHaveAttribute( 'href', 'https://phabricator.wikimedia.org/maniphest/task/edit/form/1/?tags=Tool-refill' );
		} finally {
			await stream.restore();
		}
	} );

	// Replaces the intro message with a fake translation, filling in $1 like banana-i18n does, then opens the dialog.
	async function openWithTranslatedIntro( translation ) {
		await browser.url( '/' );
		await browser.execute( ( fakeTranslation ) => {
			const mixin = window.app.$.appContext.mixins.find( ( item ) => item.methods && item.methods.msg );
			const original = mixin.methods.msg;
			mixin.methods.msg = function ( ...args ) {
				return args[ 0 ] === 'report-manual-template-intro' ? fakeTranslation.replace( '$1', args[ 1 ] ) : original.apply( this, args );
			};
			window.app.$router.push( '/result/fixWikipage/test-id' );
		}, translation );
		return openChangeDetails();
	}

	it( 'shows a translation without [$1 ...] as plain text', async () => {
		const stream = await mockResultWithOneChange();
		try {
			const intro = await openWithTranslatedIntro( '<Por favor> incluya lo siguiente al informar:' );
			await expect( intro ).toHaveText( expect.stringContaining( '<Por favor> incluya lo siguiente al informar:' ) );
			await expect( intro.$( 'a' ) ).not.toBeExisting();
		} finally {
			await stream.restore();
		}
	} );

	it( 'renders translated HTML and other links as text, and links only [$1 ...]', async () => {
		const stream = await mockResultWithOneChange();
		try {
			const intro = await openWithTranslatedIntro( '<b>Incluya</b> [javascript:alert(1) esto] al [$1 informar]:' );
			await expect( intro ).toHaveText( expect.stringContaining( '<b>Incluya</b> [javascript:alert(1) esto] al informar:' ) );
			await expect( intro.$$( 'a' ) ).toBeElementsArrayOfSize( 1 );
			await expect( intro.$( 'a' ) ).toHaveText( 'informar' );
			await expect( intro.$( 'a' ) ).toHaveAttribute( 'href', 'https://phabricator.wikimedia.org/maniphest/task/edit/form/1/?tags=Tool-refill' );
		} finally {
			await stream.restore();
		}
	} );
} );

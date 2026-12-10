const {
	HTTP_STATUS_OK,
	HTTP_STATUS_ACCEPTED,
	requestApi,
	waitForTaskResult
} = require( '../helpers/backend-api.js' );

describe( 'Fixture-backed citation processing', function () {
	this.timeout( 180000 );

	it( 'preserves exact news and journal metadata and reports unresolved citations', async () => {
		await browser.url( 'http://localhost:5000/' );
		const web = 'https://example.com/selenium-web';
		const journal = 'https://example.com/selenium-journal';
		const rejected = [
			'https://example.com/selenium-http-error',
			'https://example.invalid/nope',
			'https://example.com/selenium-captcha'
		];
		const started = new Date();
		const submission = await requestApi( '/fixWikipage', 'POST', {
			page: 'Test',
			code: 'en',
			fam: 'wikipedia',
			preferences: { addAccessDates: true, dateFormat: { en: 'mdy' } },
			wikicode: [ web, ...rejected, journal ].map( ( url ) => `<ref>${url}</ref>` ).join( '\n' )
		} );
		await expect( submission.status ).toBe( HTTP_STATUS_ACCEPTED );
		const response = await waitForTaskResult( submission.data );
		await expect( response.status ).toBe( HTTP_STATUS_OK );
		await expect( response.data.state ).toBe( 'SUCCESS' );

		const { changes, errors, markedWikicode, wikicode } = response.data.info;
		const dateFormat = new Intl.DateTimeFormat( 'en-US', {
			timeZone: 'UTC',
			year: 'numeric',
			month: 'long',
			day: 'numeric'
		} );
		const dates = [ ...wikicode.matchAll( /\|accessdate=([^|}]+)/g ) ].map( ( match ) => match[ 1 ] );
		const expectedDates = [ started, new Date() ].map( ( date ) => dateFormat.format( date ) );
		await expect( dates ).toHaveLength( 2 );
		for ( const date of dates ) {
			await expect( expectedDates ).toContain( date );
		}

		const expected = [
			`<ref>{{Cite web|url=${web}|title=Fixture café report|website=Fixture News|accessdate=ACCESS_DATE}}</ref>`,
			...rejected.map( ( url ) => `<ref>${url}</ref>` ),
			`<ref>{{Cite journal|url=${journal}|title=Fixture journal article` +
				'|first1=Joydeb|last1=Majumder|first2=Tamara|last2=Minko|date=January 5, 2021' +
				'|journal=Fixture Journal|volume=23|issue=1|pages=14|accessdate=ACCESS_DATE|via=PubMed' +
				'|doi=10.1208/s12248-020-00532-2|pmid=33400058|pmc=7784226}}</ref>'
		].join( '\n' );

		await expect( wikicode.replace( /\|accessdate=[^|}]+/g, '|accessdate=ACCESS_DATE' ) ).toBe( expected );
		await expect( changes ).toHaveLength( 2 );
		await expect( errors.map( ( error ) => error.type ).sort() ).toEqual(
			[ 'ConnectionError', 'NoTitleError', 'NoTitleError' ]
		);
		for ( const url of rejected ) {
			const error = markedWikicode.match( new RegExp( '<ref>RFLe(\\d+)LFR' +
				url.replace( /[.*+?^${}()|[\]\\]/g, '\\$&' ) + '</ref>' ) );
			await expect( error ).not.toBeNull();
			await expect( errors[ Number( error[ 1 ] ) ].type ).toBe(
				url === rejected[ 1 ] ? 'ConnectionError' : 'NoTitleError'
			);
		}
	} );
} );

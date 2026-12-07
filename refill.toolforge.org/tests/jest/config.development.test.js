'use strict';

describe( 'development configuration', () => {
	const originalApiUrl = process.env.REFILL_API_URL;

	afterEach( () => {
		if ( originalApiUrl === undefined ) {
			delete process.env.REFILL_API_URL;
		} else {
			process.env.REFILL_API_URL = originalApiUrl;
		}
		jest.resetModules();
	} );

	it( 'defaults to the test Toolforge backend', () => {
		delete process.env.REFILL_API_URL;
		jest.resetModules();
		expect( require( '../../config.development.js' ).api ).toBe( 'https://novem-test.toolforge.org' );
	} );

	it( 'uses an explicitly configured backend', () => {
		process.env.REFILL_API_URL = 'http://localhost:5000';
		jest.resetModules();
		expect( require( '../../config.development.js' ).api ).toBe( 'http://localhost:5000' );
	} );
} );

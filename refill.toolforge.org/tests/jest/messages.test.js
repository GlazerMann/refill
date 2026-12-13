'use strict';

const english = require( '../../../messages/en.json' );
const documentation = require( '../../../messages/qqq.json' );

function messageKeys( messages ) {
	return Object.keys( messages ).filter( ( key ) => key !== '@metadata' ).sort();
}

test( 'every English message has translator documentation and vice versa', () => {
	expect( messageKeys( documentation ) ).toEqual( messageKeys( english ) );
	for ( const key of messageKeys( english ) ) {
		expect( documentation[ key ] ).toMatch( /\S/ );
	}
} );

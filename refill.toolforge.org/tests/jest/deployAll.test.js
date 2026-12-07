'use strict';

const childProcess = require( 'node:child_process' );
const path = require( 'node:path' );
const deployAll = require( '../../../deployAll.js' );

afterEach( () => {
	jest.restoreAllMocks();
} );

test( 'deploys the backend and then the frontend with inherited terminal streams', () => {
	const spawn = jest.spyOn( childProcess, 'spawnSync' ).mockReturnValue( { status: 0 } );
	jest.spyOn( console, 'log' ).mockImplementation( () => {} );
	expect( deployAll() ).toBe( 0 );
	expect( spawn ).toHaveBeenCalledTimes( 2 );
	const backend = path.resolve( __dirname, '../../..', 'refill-api.toolforge.org' );
	const frontend = path.resolve( __dirname, '../../..', 'refill.toolforge.org' );
	expect( spawn.mock.calls ).toEqual( [
		[ process.execPath, [ path.join( backend, 'scripts', 'deploy.js' ) ], { cwd: backend, stdio: 'inherit' } ],
		[ process.execPath, [ path.join( frontend, 'scripts', 'deploy.js' ) ], { cwd: frontend, stdio: 'inherit' } ]
	] );
} );

test( 'stops after the backend fails', () => {
	const spawn = jest.spyOn( childProcess, 'spawnSync' ).mockReturnValue( { status: 7 } );
	jest.spyOn( console, 'log' ).mockImplementation( () => {} );
	jest.spyOn( console, 'error' ).mockImplementation( () => {} );
	expect( deployAll() ).toBe( 7 );
	expect( spawn ).toHaveBeenCalledTimes( 1 );
} );

test( 'returns a frontend deployment failure', () => {
	const spawn = jest.spyOn( childProcess, 'spawnSync' )
		.mockReturnValueOnce( { status: 0 } )
		.mockReturnValueOnce( { status: 3 } );
	jest.spyOn( console, 'log' ).mockImplementation( () => {} );
	jest.spyOn( console, 'error' ).mockImplementation( () => {} );
	expect( deployAll() ).toBe( 3 );
	expect( spawn ).toHaveBeenCalledTimes( 2 );
} );

test( 'reports a failure to start or a signal', () => {
	const spawn = jest.spyOn( childProcess, 'spawnSync' ).mockReturnValue( { error: new Error( 'spawn failed' ) } );
	jest.spyOn( console, 'log' ).mockImplementation( () => {} );
	const error = jest.spyOn( console, 'error' ).mockImplementation( () => {} );
	expect( deployAll() ).toBe( 1 );
	expect( error.mock.calls[ 0 ][ 0 ] ).toMatch( /spawn failed/ );
	spawn.mockReturnValue( { signal: 'SIGTERM' } );
	expect( deployAll() ).toBe( 1 );
	expect( error.mock.calls[ 1 ][ 0 ] ).toMatch( /SIGTERM/ );
} );

test( 'rejects options instead of silently ignoring them', () => {
	const spawn = jest.spyOn( childProcess, 'spawnSync' ).mockReturnValue( { status: 0 } );
	jest.spyOn( console, 'error' ).mockImplementation( () => {} );
	expect( deployAll( [ '--npm-install' ] ) ).toBe( 1 );
	expect( spawn ).not.toHaveBeenCalled();
} );

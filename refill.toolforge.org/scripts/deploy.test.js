'use strict';
/* eslint-disable security/detect-non-literal-fs-filename */

const fs = require( 'node:fs' );
const os = require( 'node:os' );
const path = require( 'node:path' );
const { EventEmitter } = require( 'node:events' );

jest.mock( 'node:child_process', () => ( {
	spawn: jest.fn(),
	spawnSync: jest.fn()
} ) );

const { spawn, spawnSync } = require( 'node:child_process' );
const Deploy = require( './deploy.js' );

function temporaryDirectory( name ) {
	return fs.mkdtempSync( path.join( os.tmpdir(), name ) );
}

function existsBuiltOutput( file ) {
	return file.endsWith( 'index.html' ) || file.endsWith( '.lighttpd.conf' );
}

describe( 'Deploy', () => {
	beforeEach( () => {
		jest.clearAllMocks();
	} );

	test( 'reads deployment flags and config paths in the constructor', () => {
		const originalArgv = process.argv;
		process.argv = [ 'node', 'deploy.js', '--skip-build', '--dry-run' ];
		const deploy = new Deploy();
		process.argv = originalArgv;

		expect( deploy.skipBuild ).toBe( true );
		expect( deploy.dryRun ).toBe( true );
		expect( deploy.frontendDir ).toBe( path.resolve( __dirname, '..' ) );
		expect( deploy.distDir ).toBe( path.join( deploy.frontendDir, 'dist' ) );
		expect( deploy.credentialsPath ).toBe( path.join( __dirname, 'credentials.txt' ) );
	} );

	test( 'loads and validates credentials', () => {
		const temp = temporaryDirectory( 'refill-deploy-test-' );
		const keyPath = path.join( temp, 'ssh-key' );
		fs.writeFileSync( keyPath, 'private-key' );
		fs.writeFileSync( path.join( temp, 'credentials.txt' ), [
			'TOOLFORGE_USERNAME=example',
			`TOOLFORGE_SSH_KEY_PATH=${ keyPath }`,
			'TOOLFORGE_TOOL_NAME=novem-test'
		].join( '\n' ) );
		const deploy = new Deploy();
		deploy.credentialsPath = path.join( temp, 'credentials.txt' );

		expect( deploy.loadCredentials() ).toEqual( {
			TOOLFORGE_USERNAME: 'example',
			TOOLFORGE_SSH_KEY_PATH: keyPath,
			TOOLFORGE_TOOL_NAME: 'novem-test'
		} );
		fs.rmSync( temp, { recursive: true, force: true } );
	} );

	test( 'rejects invalid tool names in credentials', () => {
		const temp = temporaryDirectory( 'refill-deploy-invalid-test-' );
		const keyPath = path.join( temp, 'ssh-key' );
		fs.writeFileSync( keyPath, 'private-key' );
		fs.writeFileSync( path.join( temp, 'credentials.txt' ), [
			'TOOLFORGE_USERNAME=example',
			`TOOLFORGE_SSH_KEY_PATH=${ keyPath }`,
			'TOOLFORGE_TOOL_NAME=Invalid Tool'
		].join( '\n' ) );
		const deploy = new Deploy();
		deploy.credentialsPath = path.join( temp, 'credentials.txt' );
		const exitSpy = jest.spyOn( process, 'exit' ).mockImplementation( () => undefined );
		const errorSpy = jest.spyOn( console, 'error' ).mockImplementation( () => undefined );

		deploy.loadCredentials();

		expect( exitSpy ).toHaveBeenCalledWith( 1 );
		expect( errorSpy ).toHaveBeenCalledWith( 'Error: TOOLFORGE_TOOL_NAME must contain only lowercase letters, digits and hyphens.' );

		exitSpy.mockRestore();
		errorSpy.mockRestore();
		fs.rmSync( temp, { recursive: true, force: true } );
	} );

	test( 'build runs install before the production build', () => {
		spawnSync.mockReturnValue( { status: 0 } );
		const deploy = new Deploy();

		deploy.build();

		expect( spawnSync ).toHaveBeenNthCalledWith( 1, 'npm install', {
			cwd: deploy.frontendDir,
			stdio: 'inherit',
			shell: true
		} );
		expect( spawnSync ).toHaveBeenNthCalledWith( 2, 'npm run build', {
			cwd: deploy.frontendDir,
			stdio: 'inherit',
			shell: true
		} );
	} );

	test( 'deploy wipes public_html, uploads both archives, and verifies the upload', async () => {
		const deploy = new Deploy();
		const creds = {
			TOOLFORGE_USERNAME: 'example',
			TOOLFORGE_SSH_KEY_PATH: 'key',
			TOOLFORGE_TOOL_NAME: 'novem-test'
		};
		deploy.remote = jest.fn().mockResolvedValue();
		deploy.tarDist = jest.fn().mockReturnValue( 'dist-stream' );
		deploy.tarLighttpdConfig = jest.fn().mockReturnValue( 'config-stream' );

		await deploy.deploy( creds );

		expect( deploy.remote ).toHaveBeenNthCalledWith( 1, creds, 'cd ~/public_html && find . -mindepth 1 -delete' );
		expect( deploy.remote ).toHaveBeenNthCalledWith( 2, creds, 'cd ~/public_html && tar -xf -', 'dist-stream' );
		expect( deploy.remote ).toHaveBeenNthCalledWith( 3, creds, 'cd ~ && tar -xf -', 'config-stream' );
		expect( deploy.remote ).toHaveBeenNthCalledWith( 4, creds, 'ls -la ~/public_html' );
	} );

	test( 'execute performs a dry run without prompting or deploying', async () => {
		const deploy = new Deploy();
		deploy.skipBuild = true;
		deploy.dryRun = true;
		deploy.loadCredentials = jest.fn().mockReturnValue( { TOOLFORGE_TOOL_NAME: 'novem-test' } );
		deploy.setupPassphrase = jest.fn();
		deploy.deploy = jest.fn();
		const existsSpy = jest.spyOn( fs, 'existsSync' ).mockImplementation( existsBuiltOutput );
		const logSpy = jest.spyOn( console, 'log' ).mockImplementation( () => undefined );

		await deploy.execute();

		expect( logSpy ).toHaveBeenCalledWith( expect.stringContaining( 'Dry run:' ) );
		expect( deploy.setupPassphrase ).not.toHaveBeenCalled();
		expect( deploy.deploy ).not.toHaveBeenCalled();

		logSpy.mockRestore();
		existsSpy.mockRestore();
	} );

	test( 'tar methods pass the expected directories to tar', () => {
		const stdout = new EventEmitter();
		const fakeTar = new EventEmitter();
		fakeTar.stdout = stdout;
		spawn.mockReturnValue( fakeTar );
		const deploy = new Deploy();

		expect( deploy.tarDist() ).toBe( stdout );
		expect( spawn ).toHaveBeenLastCalledWith(
			'tar',
			[ '-C', deploy.distDir, '-cf', '-', '.' ],
			{ stdio: [ 'ignore', 'pipe', 'inherit' ] }
		);

		expect( deploy.tarLighttpdConfig() ).toBe( stdout );
		expect( spawn ).toHaveBeenLastCalledWith(
			'tar',
			[ '-C', deploy.frontendDir, '-cf', '-', '.lighttpd.conf' ],
			{ stdio: [ 'ignore', 'pipe', 'inherit' ] }
		);
	} );
} );

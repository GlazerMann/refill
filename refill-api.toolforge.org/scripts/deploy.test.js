'use strict';

const assert = require( 'node:assert/strict' );
const fs = require( 'node:fs' );
const os = require( 'node:os' );
const path = require( 'node:path' );
const { spawnSync } = require( 'node:child_process' );
const { test } = require( 'node:test' );
const { buildPythonDependencies, createArchive, deploymentCommand } = require( './deploy.js' );

function run( command, args, options = {} ) {
	const result = spawnSync( command, args, { encoding: 'utf8', ...options } );
	assert.equal( result.status, 0, `${ command } failed: ${ result.error || result.stderr }` );
	return result.stdout;
}

function write( root, name, content ) {
	const file = path.join( root, name );
	fs.mkdirSync( path.dirname( file ), { recursive: true } );
	fs.writeFileSync( file, content );
}

test( 'deployment preserves remote protected paths except tracked local files', ( t ) => {
	const temp = fs.mkdtempSync( path.join( os.tmpdir(), 'refill-deploy-test-' ) );
	t.after( () => fs.rmSync( temp, { recursive: true, force: true } ) );
	const local = path.join( temp, 'local' );
	const home = path.join( temp, 'home' );
	const archive = path.join( temp, 'deploy.tar' );
	fs.mkdirSync( local );
	fs.mkdirSync( home );
	run( 'git', [ 'init', '-q' ], { cwd: local } );
	write( local, '.kube/tracked', 'tracked replacement' );
	write( local, '.bashrc', 'tracked bashrc' );
	write( local, 'tracked.txt', 'tracked' );
	run( 'git', [ 'add', '.kube/tracked', '.bashrc', 'tracked.txt' ], { cwd: local } );
	write( local, '.kube/local-only', 'do not upload' );
	write( local, '.profile', 'do not upload' );
	write( local, 'logs/local-only', 'do not upload' );
	write( local, 'untracked.txt', 'untracked' );
	write( local, 'folder with spaces/file.txt', 'spaces' );
	write( local, '.gitignore', 'ignored.txt\n' );
	write( local, 'ignored.txt', 'ignored but uploaded' );
	write( local, 'www/python/venv/bin/celery', '#!/bin/sh\n' );
	fs.mkdirSync( path.join( local, 'empty directory' ) );
	write( home, '.kube/tracked', 'old tracked' );
	write( home, '.kube/keep', 'keep' );
	write( home, '.toolskube/keep', 'toolskube' );
	write( home, '.profile', 'remote profile' );
	write( home, '.bashrc', 'old bashrc' );
	write( home, '.bash_history', 'history' );
	write( home, '.bash_logout', 'logout' );
	write( home, 'replica.my.cnf', 'database config' );
	write( home, 'logs/keep', 'remote log' );
	write( home, '.hidden-old', 'delete' );
	write( home, 'old/file', 'delete' );

	createArchive( local, archive );
	const gitPath = run( 'git', [ '--exec-path' ] ).trim();
	const bash = process.platform === 'win32' ?
		path.resolve( gitPath, '..', '..', '..', 'bin', 'bash.exe' ) : 'bash';
	const deploymentOutput = run( bash, [ '-c', deploymentCommand() ], {
		env: { ...process.env, HOME: home },
		input: fs.readFileSync( archive ),
		encoding: null
	} );
	const deploymentMilestones = [
		'Removing existing unprotected files...',
		'Extracting deployment archive...',
		'Restoring virtual environment executable permissions...',
		'Remote file deployment complete.'
	];
	let previousMilestone = -1;
	for ( const milestone of deploymentMilestones ) {
		const currentMilestone = deploymentOutput.indexOf( milestone );
		assert.ok( currentMilestone > previousMilestone, `missing or out-of-order milestone: ${ milestone }` );
		previousMilestone = currentMilestone;
	}

	const read = ( name ) => fs.readFileSync( path.join( home, name ), 'utf8' );
	assert.equal( read( '.kube/tracked' ), 'tracked replacement' );
	assert.equal( read( '.kube/keep' ), 'keep' );
	assert.equal( read( '.toolskube/keep' ), 'toolskube' );
	assert.equal( read( '.bashrc' ), 'tracked bashrc' );
	assert.equal( read( '.profile' ), 'remote profile' );
	assert.equal( read( '.bash_history' ), 'history' );
	assert.equal( read( '.bash_logout' ), 'logout' );
	assert.equal( read( 'replica.my.cnf' ), 'database config' );
	assert.equal( read( 'logs/keep' ), 'remote log' );
	assert.equal( read( 'untracked.txt' ), 'untracked' );
	assert.equal( read( 'ignored.txt' ), 'ignored but uploaded' );
	assert.equal( read( 'folder with spaces/file.txt' ), 'spaces' );
	assert.equal( read( 'www/python/venv/bin/celery' ), '#!/bin/sh\n' );
	if ( process.platform !== 'win32' ) {
		assert.ok( fs.statSync( path.join( home, 'www/python/venv/bin/celery' ) ).mode & 0o111 );
	}
	assert.equal( fs.statSync( path.join( home, 'empty directory' ) ).isDirectory(), true );
	for ( const name of [ '.kube/local-only', 'logs/local-only', '.hidden-old', 'old' ] ) {
		assert.equal( fs.existsSync( path.join( home, name ) ), false, name );
	}
} );

test( 'archive creation fails if tracked files cannot be determined', ( t ) => {
	const temp = fs.mkdtempSync( path.join( os.tmpdir(), 'refill-deploy-test-' ) );
	t.after( () => fs.rmSync( temp, { recursive: true, force: true } ) );
	assert.throws( () => createArchive( temp, path.join( temp, 'deploy.tar' ) ), /Could not list tracked files/ );
} );

test( 'builds a Python 3.7 virtual environment with Docker before replacing the old one', ( t ) => {
	const temp = fs.mkdtempSync( path.join( os.tmpdir(), 'refill-deploy-test-' ) );
	t.after( () => fs.rmSync( temp, { recursive: true, force: true } ) );
	const pythonDir = path.join( temp, 'www', 'python' );
	const venv = path.join( pythonDir, 'venv' );
	const dockerCalls = [];
	write( temp, 'www/python/venv/old-file', 'old environment' );

	buildPythonDependencies( 'novem-test', pythonDir, ( args, toolName ) => {
		dockerCalls.push( { args, toolName } );
		if ( args[ 1 ] === 'run' ) {
			write( temp, 'www/python/venv/new-file', 'new environment' );
		}
	} );

	assert.deepEqual( dockerCalls[ 0 ].args, [ 'compose', 'build', 'refill-api' ] );
	assert.deepEqual( dockerCalls[ 1 ].args.slice( 0, 5 ), [ 'compose', 'run', '--rm', 'refill-api', 'bash' ] );
	assert.ok( dockerCalls.every( ( call ) => call.toolName === 'novem-test' ) );
	assert.match( dockerCalls[ 1 ].args[ 6 ], /venv=\/data\/project\/novem-test\/www\/python\/venv/ );
	assert.match( dockerCalls[ 1 ].args[ 6 ], /python3\.7 -m venv --copies/ );
	assert.match( dockerCalls[ 1 ].args[ 6 ], /pip install -r \/data\/project\/novem-test\/www\/python\/src\/requirements\.txt/ );
	assert.equal( fs.existsSync( path.join( venv, 'old-file' ) ), false );
	assert.equal( fs.readFileSync( path.join( venv, 'new-file' ), 'utf8' ), 'new environment' );
	assert.equal( fs.existsSync( path.join( pythonDir, `.venv-backup-${ process.pid }` ) ), false );
} );

test( 'restores the previous Python environment if Docker setup fails', ( t ) => {
	const temp = fs.mkdtempSync( path.join( os.tmpdir(), 'refill-deploy-test-' ) );
	t.after( () => fs.rmSync( temp, { recursive: true, force: true } ) );
	const pythonDir = path.join( temp, 'www', 'python' );
	const venv = path.join( pythonDir, 'venv' );
	write( temp, 'www/python/venv/old-file', 'old environment' );

	assert.throws( () => buildPythonDependencies( 'novem-test', pythonDir, ( args ) => {
		if ( args[ 1 ] === 'run' ) {
			write( temp, 'www/python/venv/partial-file', 'partial environment' );
			throw new Error( 'Docker setup failed' );
		}
	} ), /Docker setup failed/ );

	assert.equal( fs.readFileSync( path.join( venv, 'old-file' ), 'utf8' ), 'old environment' );
	assert.equal( fs.existsSync( path.join( venv, 'partial-file' ) ), false );
	assert.equal( fs.existsSync( path.join( pythonDir, `.venv-backup-${ process.pid }` ) ), false );
} );

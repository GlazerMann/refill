#!/usr/bin/env node
'use strict';

const childProcess = require( 'node:child_process' );
const path = require( 'node:path' );

function deployAll( args = [] ) {
	if ( args.length ) {
		console.error( 'Options are not supported. Run the individual deploy scripts to use their options.' );
		return 1;
	}

	for ( const component of [ 'refill-api.toolforge.org', 'refill.toolforge.org' ] ) {
		const cwd = path.join( __dirname, component );
		console.log( `Deploying ${ component }...` );
		const result = childProcess.spawnSync(
			process.execPath,
			[ path.join( cwd, 'scripts', 'deploy.js' ) ],
			{ cwd, stdio: 'inherit' }
		);
		if ( result.error ) {
			console.error( `Could not start deployment for ${ component }: ${ result.error.message }` );
			return 1;
		}
		if ( result.signal ) {
			console.error( `Deployment for ${ component } stopped by ${ result.signal }.` );
			return 1;
		}
		if ( result.status !== 0 ) {
			console.error( `Deployment for ${ component } failed with exit code ${ result.status }.` );
			return result.status || 1;
		}
	}
	return 0;
}

if ( require.main === module ) {
	process.exitCode = deployAll( process.argv.slice( 2 ) );
}

module.exports = deployAll;

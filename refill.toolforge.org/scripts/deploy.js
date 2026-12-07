#!/usr/bin/env node
/*
 * Deploys the ReFill front end to Toolforge, following README.md -> "How to deploy":
 *   1. npm install && npm run build (locally)
 *   2. SSH into login.toolforge.org and `become` the tool account
 *   3. Delete everything in ~/public_html/
 *   4. Upload the contents of the local dist/ directory into ~/public_html/
 *   5. Upload .lighttpd.conf into the tool account's home directory
 *
 * Usage: npm run deploy [-- --skip-build] [-- --dry-run]
 *
 * Requires Node 18+ and the OpenSSH client (ssh) plus tar on your PATH.
 * Credentials are read from scripts/credentials.txt (copy scripts/credentials.example.txt).
 * See https://wikitech.wikimedia.org/wiki/Help:Toolforge/Quickstart#Log_in_to_Toolforge
 */
/* eslint-disable n/no-process-exit, security/detect-non-literal-fs-filename */
'use strict';

const fs = require( 'fs' );
const os = require( 'os' );
const path = require( 'path' );
const { spawn, spawnSync } = require( 'child_process' );

class Deploy {
	constructor() {
		this.args = new Set( process.argv.slice( 2 ) );
		this.skipBuild = this.args.has( '--skip-build' );
		this.dryRun = this.args.has( '--dry-run' );
		this.frontendDir = path.resolve( __dirname, '..' );
		this.distDir = path.join( this.frontendDir, 'dist' );
		this.lighttpdConfigPath = path.join( this.frontendDir, '.lighttpd.conf' );
		this.credentialsPath = path.join( __dirname, 'credentials.txt' );
		this.sshEnv = process.env;
		this.askpass = null;
		this.keyCopyDir = null;
	}

	async execute() {
		// ssh runs this script as its SSH_ASKPASS helper (see makeAskpass) to get the key passphrase.
		if ( this.args.has( '--askpass' ) ) {
			process.stdout.write( ( process.env.REFILL_SSH_PASSPHRASE || '' ) + '\n' );
			process.exit( 0 );
		}

		const creds = this.loadCredentials();

		if ( !this.skipBuild ) {
			this.build();
		}
		if ( !fs.existsSync( path.join( this.distDir, 'index.html' ) ) ) {
			this.fail( `${ this.distDir } does not contain a build (no index.html). Run without --skip-build.` );
		}
		if ( !fs.existsSync( this.lighttpdConfigPath ) ) {
			this.fail( `${ this.lighttpdConfigPath } does not exist.` );
		}

		if ( this.dryRun ) {
			console.log( `Dry run: would wipe ~/public_html/ for tool "${ creds.TOOLFORGE_TOOL_NAME }", upload ${ this.distDir }, and upload ${ this.lighttpdConfigPath } to ~/.` );
			return;
		}

		await this.setupPassphrase();
		this.secureKeyIfNeeded( creds );
		try {
			await this.deploy( creds );
		} finally {
			if ( this.askpass ) {
				this.askpass.cleanup();
			}
			if ( this.keyCopyDir ) {
				fs.rmSync( this.keyCopyDir, { recursive: true, force: true } );
			}
		}
	}

	fail( message ) {
		console.error( `Error: ${ message }` );
		process.exit( 1 );
	}

	loadCredentials() {
		if ( !fs.existsSync( this.credentialsPath ) ) {
			this.fail( 'scripts/credentials.txt not found. Copy scripts/credentials.example.txt to scripts/credentials.txt and fill it in.' );
		}
		const creds = {};
		for ( const rawLine of fs.readFileSync( this.credentialsPath, 'utf8' ).split( /\r?\n/ ) ) {
			const line = rawLine.trim();
			if ( !line || line.startsWith( '#' ) ) {
				continue;
			}
			const eq = line.indexOf( '=' );
			if ( eq === -1 ) {
				continue;
			}
			creds[ line.slice( 0, eq ).trim() ] = line.slice( eq + 1 ).trim().replace( /^(["'])(.*)\1$/, '$2' );
		}
		for ( const key of [ 'TOOLFORGE_USERNAME', 'TOOLFORGE_SSH_KEY_PATH', 'TOOLFORGE_TOOL_NAME' ] ) {
			if ( !creds[ key ] ) {
				this.fail( `${ key } is missing from scripts/credentials.txt.` );
			}
		}
		creds.TOOLFORGE_SSH_KEY_PATH = creds.TOOLFORGE_SSH_KEY_PATH.replace( /^~(?=[\\/])/, os.homedir() );
		if ( !fs.existsSync( creds.TOOLFORGE_SSH_KEY_PATH ) ) {
			this.fail( `SSH key not found: ${ creds.TOOLFORGE_SSH_KEY_PATH }` );
		}
		// These values end up in a remote shell command, so keep them strict.
		if ( !/^[a-z0-9][a-z0-9-]*$/.test( creds.TOOLFORGE_TOOL_NAME ) ) {
			this.fail( 'TOOLFORGE_TOOL_NAME must contain only lowercase letters, digits and hyphens.' );
		}
		return creds;
	}

	// Reads a line from the terminal without echoing it.
	promptHidden( question ) {
		return new Promise( ( resolve ) => {
			if ( !process.stdin.isTTY ) {
				this.fail( 'A passphrase is needed but there is no terminal to prompt on.' );
			}
			process.stdout.write( question );
			let input = '';
			process.stdin.setRawMode( true );
			process.stdin.resume();
			process.stdin.setEncoding( 'utf8' );
			const onData = ( chunk ) => {
				for ( const ch of chunk ) {
					if ( ch === '\r' || ch === '\n' || ch === '\u0004' ) {
						process.stdin.setRawMode( false );
						process.stdin.pause();
						process.stdin.removeListener( 'data', onData );
						process.stdout.write( '\n' );
						resolve( input );
						return;
					} else if ( ch === '\u0003' ) {
						process.stdout.write( '\n' );
						process.exit( 130 );
					} else if ( ch === '\u007f' || ch === '\b' ) {
						input = input.slice( 0, -1 );
					} else {
						input += ch;
					}
				}
			};
			process.stdin.on( 'data', onData );
		} );
	}

	// Creates a tiny executable that ssh uses (via SSH_ASKPASS) to obtain the passphrase non-interactively.
	// The passphrase itself is only passed through an environment variable, never written to disk.
	makeAskpass() {
		const dir = fs.mkdtempSync( path.join( os.tmpdir(), 'refill-askpass-' ) );
		const isWindows = process.platform === 'win32';
		const file = path.join( dir, isWindows ? 'askpass.cmd' : 'askpass.sh' );
		const body = isWindows ?
			`@"${ process.execPath }" "${ __filename }" --askpass\r\n` :
			`#!/bin/sh\nexec "${ process.execPath }" "${ __filename }" --askpass\n`;
		fs.writeFileSync( file, body, { mode: 0o700 } );
		return { file, cleanup: () => fs.rmSync( dir, { recursive: true, force: true } ) };
	}

	async setupPassphrase() {
		const passphrase = await this.promptHidden( 'SSH key passphrase: ' );
		this.askpass = this.makeAskpass();
		this.sshEnv = {
			...process.env,
			REFILL_SSH_PASSPHRASE: passphrase,
			SSH_ASKPASS: this.askpass.file,
			SSH_ASKPASS_REQUIRE: 'force',
			// Older OpenSSH only uses SSH_ASKPASS when DISPLAY is set
			DISPLAY: process.env.DISPLAY || 'refill-deploy'
		};
	}

	secureKeyIfNeeded( creds ) {
		if ( process.platform !== 'win32' || !creds.TOOLFORGE_SSH_KEY_PATH.startsWith( '\\\\' ) ) {
			return;
		}
		this.keyCopyDir = fs.mkdtempSync( path.join( os.tmpdir(), 'refill-key-' ) );
		const copy = path.join( this.keyCopyDir, 'key' );
		fs.copyFileSync( creds.TOOLFORGE_SSH_KEY_PATH, copy );
		const user = `${ process.env.USERDOMAIN }\\${ process.env.USERNAME }`;
		for ( const aclArgs of [ [ copy, '/inheritance:r' ], [ copy, '/grant:r', `${ user }:(R,D)` ] ] ) {
			const result = spawnSync( 'icacls', aclArgs, { stdio: 'ignore' } );
			if ( result.status !== 0 ) {
				this.fail( 'Could not restrict permissions on the temporary copy of the SSH key.' );
			}
		}
		creds.TOOLFORGE_SSH_KEY_PATH = copy;
	}

	// Takes a full command line (no user input involved) so the shell can resolve npm.cmd on Windows
	// without Node's DEP0190 warning, which only fires when args are passed alongside shell: true.
	run( commandLine, cwd ) {
		console.log( `> ${ commandLine }` );
		const result = spawnSync( commandLine, { cwd, stdio: 'inherit', shell: true } );
		if ( result.status !== 0 ) {
			this.fail( `${ commandLine } failed.` );
		}
	}

	build() {
		this.run( 'npm install', this.frontendDir );
		this.run( 'npm run build', this.frontendDir );
	}

	// Logs into Toolforge over SSH, becomes the tool account, and runs a command.
	// Optionally feeds a stream (tar) to the remote command's stdin.
	remote( creds, remoteCommand, stdinSource ) {
		return new Promise( ( resolve, reject ) => {
			const sshArgs = [
				'-i', creds.TOOLFORGE_SSH_KEY_PATH,
				'-o', 'IdentitiesOnly=yes',
				'-o', 'StrictHostKeyChecking=accept-new',
				`${ creds.TOOLFORGE_USERNAME }@login.toolforge.org`,
				`become ${ creds.TOOLFORGE_TOOL_NAME } bash -c '${ remoteCommand }'`
			];
			console.log( `> ssh ${ sshArgs.join( ' ' ) }` );
			const ssh = spawn( 'ssh', sshArgs, { env: this.sshEnv, stdio: [ stdinSource ? 'pipe' : 'inherit', 'inherit', 'inherit' ] } );
			if ( stdinSource ) {
				stdinSource.pipe( ssh.stdin );
			}
			ssh.on( 'error', reject );
			ssh.on( 'close', ( code ) => code === 0 ? resolve() : reject( new Error( `ssh exited with code ${ code }` ) ) );
		} );
	}

	tarDist() {
		// bsdtar (Windows 10+) and GNU tar both support -C
		const tar = spawn( 'tar', [ '-C', this.distDir, '-cf', '-', '.' ], { stdio: [ 'ignore', 'pipe', 'inherit' ] } );
		tar.on( 'error', ( e ) => this.fail( `Could not run tar: ${ e.message }` ) );
		return tar.stdout;
	}

	tarLighttpdConfig() {
		// Archive the config by basename so it extracts directly into the tool account's home directory.
		const tar = spawn( 'tar', [ '-C', this.frontendDir, '-cf', '-', '.lighttpd.conf' ], { stdio: [ 'ignore', 'pipe', 'inherit' ] } );
		tar.on( 'error', ( e ) => this.fail( `Could not run tar: ${ e.message }` ) );
		return tar.stdout;
	}

	async deploy( creds ) {
		// Empty public_html (including dotfiles, but not the directory itself).
		await this.remote( creds, 'cd ~/public_html && find . -mindepth 1 -delete' );
		// Upload the contents of dist/ into public_html.
		await this.remote( creds, 'cd ~/public_html && tar -xf -', this.tarDist() );
		// Upload .lighttpd.conf into the tool account's home directory.
		await this.remote( creds, 'cd ~ && tar -xf -', this.tarLighttpdConfig() );
		await this.remote( creds, 'ls -la ~/public_html' );

		console.log( '\nDeploy complete. Hard refresh (Ctrl+F5) when visiting https://refill.toolforge.org/' );
	}
}

module.exports = Deploy;
module.exports.Deploy = Deploy;

if ( require.main === module ) {
	const deploy = new Deploy();
	deploy.execute().catch( ( e ) => deploy.fail( e.message ) );
}

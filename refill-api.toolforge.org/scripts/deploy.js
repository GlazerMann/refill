#!/usr/bin/env node
/*
 * Deploys the ReFill back end to Toolforge:
 *   1. Build the target Python virtual environment with Docker
 *   2. SSH into login.toolforge.org and `become` the tool account
 *   3. Stop the ReFill webservice and jobs before replacing their files
 *   4. Upload the files, recreate Redis and the worker, and start the webservice
 *   5. Run the backend Selenium tests
 *
 * Usage: node scripts/deploy.js [--dry-run] [--quick]
 *
 * Requires Node 18+, Git, Docker Compose, the OpenSSH client (ssh), and tar on your PATH.
 * Credentials are read from scripts/credentials.txt (copy scripts/credentials.example.txt).
 * See https://wikitech.wikimedia.org/wiki/Help:Toolforge/Quickstart#Log_in_to_Toolforge
 */
/* eslint-disable n/no-process-exit, security/detect-non-literal-fs-filename */
'use strict';

const fs = require( 'fs' );
const os = require( 'os' );
const path = require( 'path' );
const readline = require( 'readline' );
const { spawn, spawnSync } = require( 'child_process' );

class Deploy {
	constructor() {
		this.args = new Set( process.argv.slice( 2 ) );
		this.dryRun = this.args.has( '--dry-run' );
		this.quick = this.args.has( '--quick' );
		this.apiDir = path.resolve( __dirname, '..' );
		this.frontendDir = path.resolve( this.apiDir, '..', 'refill.toolforge.org' );
		this.seleniumRunner = path.join( this.frontendDir, 'node_modules', '@wdio', 'cli', 'bin', 'wdio.js' );
		this.credentialsPath = path.join( __dirname, 'credentials.txt' );
		this.protectedDirectories = [ '.kube', '.toolskube', 'logs' ];
		this.protectedFiles = [ '.bash_history', '.bash_logout', '.bashrc', '.profile', 'replica.my.cnf' ];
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
		if ( !this.dryRun && !fs.existsSync( this.seleniumRunner ) ) {
			this.fail( 'Frontend Selenium dependencies are missing. Run npm ci in /refill.toolforge.org/ folder before deploying.' );
		}
		const archiveDir = fs.mkdtempSync( path.join( os.tmpdir(), 'refill-deploy-' ) );
		try {
			const archivePath = path.join( archiveDir, 'deploy.tar' );
			if ( !this.dryRun ) {
				await this.setupPassphrase();
				console.log( 'SSH passphrase captured. Preparing the Toolforge connection.' );
				this.secureKeyIfNeeded( creds );
				this.preparePythonDependencies( creds, this.quick );
			}
			this.createArchive( this.apiDir, archivePath );
			console.warn( 'Warning: the upload includes ignored files other than scripts/credentials.txt. Toolforge files may be publicly readable.' );
			if ( this.dryRun ) {
				console.log( `Dry run: would ${ this.quick ? 'reuse the local Python environment' : 'build the Python environment with Docker' }, rebuild ReFill infrastructure, replace files for "${ creds.TOOLFORGE_TOOL_NAME }" using ${ creds.TOOLFORGE_WEBSERVICE_TYPE }, and run backend Selenium tests.` );
				return;
			}
			console.log( 'Connecting to Toolforge; the archive will be streamed after the remote checks.' );
			const command = this.toolforgeDeploymentCommand( creds.TOOLFORGE_TOOL_NAME, creds.TOOLFORGE_WEBSERVICE_TYPE );
			await this.remote( creds, command, fs.createReadStream( archivePath ), fs.statSync( archivePath ).size );
			console.log( '\nBack-end deployment complete.' );
			console.log( 'Running backend Selenium tests...' );
			process.exitCode = await this.runBackendSeleniumTests();
		} finally {
			if ( this.askpass ) {
				this.askpass.cleanup();
			}
			if ( this.keyCopyDir ) {
				fs.rmSync( this.keyCopyDir, { recursive: true, force: true } );
			}
			fs.rmSync( archiveDir, { recursive: true, force: true } );
		}
	}

	fail( message ) {
		throw new Error( message );
	}

	loadCredentials( file = this.credentialsPath ) {
		if ( !fs.existsSync( file ) ) {
			this.fail( 'scripts/credentials.txt not found. Copy scripts/credentials.example.txt to scripts/credentials.txt and fill it in.' );
		}
		const creds = {};
		for ( const rawLine of fs.readFileSync( file, 'utf8' ).split( /\r?\n/ ) ) {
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
		for ( const key of [ 'TOOLFORGE_USERNAME', 'TOOLFORGE_SSH_KEY_PATH', 'TOOLFORGE_TOOL_NAME', 'TOOLFORGE_WEBSERVICE_TYPE', 'REDIS_PASSWORD' ] ) {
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
		if ( !/^python3\.[0-9]+$/.test( creds.TOOLFORGE_WEBSERVICE_TYPE ) ) {
			this.fail( 'TOOLFORGE_WEBSERVICE_TYPE must be a Python 3 image name, such as python3.13.' );
		}
		if ( /[\r\n\0]/.test( creds.REDIS_PASSWORD ) ) {
			this.fail( 'REDIS_PASSWORD must not contain newlines or NUL characters.' );
		}
		if ( !/^[a-zA-Z0-9][a-zA-Z0-9._-]*$/.test( creds.TOOLFORGE_USERNAME ) ) {
			this.fail( 'TOOLFORGE_USERNAME contains invalid characters.' );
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

	// Prompts for the key passphrase once and sets up the environment so every ssh call can read it via SSH_ASKPASS.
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

	// OpenSSH on Windows rejects keys with loose permissions, which is always the case for keys on a WSL (\\wsl.localhost\...)
	// or other network path. Copy such a key to a temp file readable only by the current user.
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

	remote( creds, remoteCommand, stdinSource, archiveSize, spawnProcess = spawn, log = console.log ) {
		return new Promise( ( resolve, reject ) => {
			// become expands shell variables before the script runs: $namespace was empty
			// during the namespace check. Decode the script only after becoming the tool.
			const encodedCommand = Buffer.from( remoteCommand, 'utf8' ).toString( 'base64' );
			const launcher = `import base64,os;os.execvp("bash",["bash","-c",base64.b64decode("${ encodedCommand }").decode()])`;
			const sshArgs = [
				'-i', creds.TOOLFORGE_SSH_KEY_PATH,
				'-o', 'IdentitiesOnly=yes',
				'-o', 'StrictHostKeyChecking=accept-new',
				`${ creds.TOOLFORGE_USERNAME }@login.toolforge.org`,
				`become ${ creds.TOOLFORGE_TOOL_NAME } python3 -c '${ launcher }'`
			];
			log( `> ssh ${ sshArgs.slice( 0, -1 ).join( ' ' ) } become ${ creds.TOOLFORGE_TOOL_NAME } [deployment script]` );
			const ssh = spawnProcess( 'ssh', sshArgs, { env: this.sshEnv, stdio: [ 'pipe', 'pipe', 'inherit' ] } );
			const heartbeat = setInterval( () => {
				log( 'Toolforge deployment is still in progress...' );
			}, 20000 );
			let bytesSent = 0;
			let lastReportedPercent = 0;
			let ready = false;
			let inputFinished = false;
			let streamError;
			const output = readline.createInterface( { input: ssh.stdout } );
			output.on( 'line', ( line ) => {
				if ( line !== 'REFILL_DEPLOY_ARCHIVE_READY' ) {
					log( line );
					return;
				}
				if ( ready ) {
					return;
				}
				ready = true;
				stdinSource.on( 'data', ( chunk ) => {
					bytesSent += chunk.length;
					const percent = archiveSize ? Math.floor( bytesSent * 100 / archiveSize ) : 100;
					if ( percent >= lastReportedPercent + 10 || bytesSent >= archiveSize ) {
						log( `Archive read for SSH (transfer not yet confirmed): ${ Math.min( percent, 100 ) }%` );
						lastReportedPercent = percent;
					}
				} );
				stdinSource.pipe( ssh.stdin );
			} );
			stdinSource.on( 'error', ( error ) => {
				streamError = error;
				stdinSource.unpipe( ssh.stdin );
				ssh.kill();
			} );
			ssh.stdin.on( 'error', ( error ) => {
				streamError = error;
				stdinSource.unpipe( ssh.stdin );
				stdinSource.destroy();
			} );
			ssh.stdin.on( 'finish', () => {
				inputFinished = true;
			} );
			ssh.stdin.write( creds.REDIS_PASSWORD + '\n' );
			ssh.on( 'error', ( error ) => {
				streamError = error;
				stdinSource.destroy();
			} );
			ssh.on( 'close', ( code, signal ) => {
				clearInterval( heartbeat );
				stdinSource.unpipe( ssh.stdin );
				stdinSource.destroy();
				const finish = () => {
					if ( code !== 0 ) {
						reject( new Error( `ssh ${ signal ? `terminated by ${ signal }` : `exited with code ${ code }` }${ streamError ? ` (${ streamError.message })` : '' }` ) );
					} else if ( streamError ) {
						reject( new Error( `Deployment upload failed: ${ streamError.message }` ) );
					} else if ( !ready || !inputFinished || bytesSent !== archiveSize ) {
						reject( new Error( 'Deployment archive was not completely sent to SSH.' ) );
					} else {
						resolve();
					}
				};
				if ( stdinSource.closed ) {
					finish();
				} else {
					stdinSource.once( 'close', finish );
				}
			} );
		} );
	}

	trackedFiles( directory ) {
		const result = spawnSync( 'git', [ 'ls-files', '--cached', '-z', '--', '.' ], { cwd: directory } );
		if ( result.error || result.status !== 0 ) {
			this.fail( `Could not list tracked files: ${ result.error ? result.error.message : result.stderr.toString().trim() }` );
		}
		return new Set( result.stdout.toString( 'utf8' ).split( '\0' ).filter( Boolean ) );
	}

	archiveEntries( directory, tracked ) {
		const entries = [];
		const visit = ( relative ) => {
			for ( const entry of fs.readdirSync( path.join( directory, relative ), { withFileTypes: true } ) ) {
				const name = relative ? `${ relative }/${ entry.name }` : entry.name;
				if ( name === 'scripts/credentials.txt' ) {
					continue;
				}
				const root = name.split( '/' )[ 0 ];
				const protectedPath = this.protectedDirectories.includes( root ) || this.protectedFiles.includes( root );
				const trackedPath = tracked.has( name );
				const trackedDescendant = protectedPath && entry.isDirectory() &&
					[ ...tracked ].some( ( file ) => file.startsWith( `${ name }/` ) );
				if ( !protectedPath || trackedPath ) {
					entries.push( name );
				}
				if ( entry.isDirectory() && ( !protectedPath || trackedDescendant ) ) {
					visit( name );
				}
			}
		};
		visit( '' );
		return entries;
	}

	createArchive( directory, archivePath ) {
		const entries = this.archiveEntries( directory, this.trackedFiles( directory ) );
		const input = Buffer.from( entries.map( ( entry ) => `${ entry }\0` ).join( '' ), 'utf8' );
		const result = spawnSync( 'tar', [ '-C', directory, '-cf', archivePath, '--no-recursion', '--null', '-T', '-' ], {
			input,
			stdio: [ 'pipe', 'inherit', 'inherit' ]
		} );
		if ( result.error || result.status !== 0 ) {
			this.fail( `Could not create deployment archive${ result.error ? `: ${ result.error.message }` : '.' }` );
		}
	}

	deploymentCommand() {
		const exclusions = [ ...this.protectedDirectories, ...this.protectedFiles ].map( ( name ) => `! -name "${ name }"` ).join( ' ' );
		return [
			'cd ~',
			'[ "$PWD" != / ]',
			'echo "Removing existing unprotected files..."',
			`find . -mindepth 1 -maxdepth 1 ${ exclusions } -exec rm -rf -- {} +`,
			'echo "Extracting deployment archive..."',
			'tar -xf -',
			// Windows tar loses executable permissions; restore them for virtualenv commands after upload.
			'echo "Restoring virtual environment executable permissions..."',
			'if [ -d www/python/venv/bin ]; then find www/python/venv/bin -maxdepth 1 -type f ! -name "activate*" -exec chmod a+x -- {} +; fi',
			'echo "Remote file deployment complete."'
		].join( ' && ' );
	}

	removeManagedInfrastructure( toolName, webserviceType ) {
		return [
			'echo "Listing tool-owned deployments and jobs before removal..."',
			'kube get deployments -o wide --show-labels',
			'jobs=$(toolforge jobs list)',
			'printf "%s\\n" "$jobs"',
			'envvars=$(toolforge envvars list)',
			'job_exists() { printf "%s\\n" "$jobs" | grep -Eq "[|][[:space:]]*$1[[:space:]]*[|]"; }',
			'wait_for_pods() { pods=$(kube get pods -l "$1" -o name) || return; if [ -n "$pods" ]; then kube wait --for=delete $pods --timeout=120s; fi; }',
			'wait_for_deployment() { resource=$(kube get deployment "$1" --ignore-not-found -o name) || return; if [ -n "$resource" ]; then kube wait --for=delete "$resource" --timeout=120s; fi; }',
			`legacy=$(kube get deployment ${ toolName }-worker ${ toolName }-scheduler --ignore-not-found -o name)`,
			'if [ -n "$legacy" ]; then echo "Legacy deployments require a separate migration; refusing to replace files:" >&2; printf "%s\\n" "$legacy" >&2; exit 1; fi',
			`webdeployment=$(kube get deployment ${ toolName } --ignore-not-found -o name)`,
			`managedweb=$(kube get deployments -l app.kubernetes.io/managed-by=webservice,name=${ toolName } --field-selector=metadata.name=${ toolName } -o name)`,
			'if [ -n "$webdeployment" ] && [ -z "$managedweb" ]; then echo "The web deployment is not managed by webservice; refusing to remove it." >&2; exit 1; fi',
			`check_job() { existing=$(kube get deployment "$1" --ignore-not-found -o name) || return; owned=$(kube get deployments -l "app.kubernetes.io/created-by=${ toolName },app.kubernetes.io/managed-by=toolforge-jobs-framework,app.kubernetes.io/name=$1" --field-selector="metadata.name=$1" -o name) || return; if [ -n "$existing" ] && { [ -z "$owned" ] || ! job_exists "$1"; }; then echo "Job deployment $1 is not an identified Toolforge job for this tool; refusing to remove it." >&2; return 1; fi; }`,
			'check_job refill-worker',
			'check_job redis',
			'echo "Stopping ReFill webservice and jobs..."',
			`if [ -n "$managedweb" ]; then webservice ${ webserviceType } stop; fi`,
			'if job_exists refill-worker; then toolforge jobs delete refill-worker; fi',
			'if job_exists redis; then toolforge jobs delete redis; fi',
			`wait_for_deployment ${ toolName }`,
			'wait_for_deployment refill-worker',
			'wait_for_deployment redis',
			`wait_for_pods app.kubernetes.io/managed-by=webservice,name=${ toolName }`,
			`wait_for_pods app.kubernetes.io/name=refill-worker,app.kubernetes.io/managed-by=toolforge-jobs-framework,app.kubernetes.io/created-by=${ toolName }`,
			`wait_for_pods app.kubernetes.io/name=redis,app.kubernetes.io/managed-by=toolforge-jobs-framework,app.kubernetes.io/created-by=${ toolName }`,
			'echo "Removing ReFill environment settings..."',
			'if printf "%s\\n" "$envvars" | grep -Eq "^[[:space:]]*REDIS_PASSWORD[[:space:]]"; then toolforge envvars delete --yes-im-sure REDIS_PASSWORD > /dev/null; fi',
			'if printf "%s\\n" "$envvars" | grep -Eq "^[[:space:]]*CELERY_CONFIG_MODULE[[:space:]]"; then toolforge envvars delete --yes-im-sure CELERY_CONFIG_MODULE > /dev/null; fi',
			'if printf "%s\\n" "$envvars" | grep -Eq "^[[:space:]]*REFILL_TOOL_NAME[[:space:]]"; then toolforge envvars delete --yes-im-sure REFILL_TOOL_NAME > /dev/null; fi',
			'unset envvars'
		].join( ' && ' );
	}

	publicApiReadinessCommand( toolName ) {
		return `{ attempt=1; while :; do status=$(curl -fsS -o /dev/null -w "%{http_code}" --connect-timeout 5 --max-time 10 https://${ toolName }.toolforge.org/); ` +
			'curl_status=$?; if [ "$curl_status" -eq 0 ] && [ "$status" = 200 ]; then break; fi; ' +
			'if [ "$attempt" -ge 20 ]; then printf "Public API did not become ready after %s attempts (last HTTP status: %s; curl exit: %s).\\n" "$attempt" "${status:-unavailable}" "$curl_status" >&2; exit 1; fi; ' +
			'printf "Public API not ready (HTTP %s; curl exit %s); retrying (%s/20)...\\n" "${status:-unavailable}" "$curl_status" "$attempt"; sleep 3; attempt=$((attempt + 1)); done; }';
	}

	rebuildToolforge( toolName, webserviceType ) {
		const projectPath = `/data/project/${ toolName }`;
		return [
			'echo "Creating Redis and Celery settings..."',
			'printf "%s" "$redis_password" | toolforge envvars create REDIS_PASSWORD > /dev/null',
			'unset redis_password',
			'toolforge envvars create CELERY_CONFIG_MODULE celeryconfig_toolforge > /dev/null',
			`toolforge envvars create REFILL_TOOL_NAME ${ toolName } > /dev/null`,
			'toolforge jobs run --image tool-containers/redis:latest --command server --continuous --emails none --port 6379 redis',
			'kube rollout status deployment/redis --timeout=120s',
			`toolforge jobs run --image ${ webserviceType } --command "${ projectPath }/www/python/venv/bin/python -m celery --workdir ${ projectPath }/www/python/src --config celeryconfig_toolforge -A refill.tasks worker -Q refill-${ toolName } --loglevel=INFO" --continuous --emails none refill-worker`,
			'kube rollout status deployment/refill-worker --timeout=120s',
			'echo "Waiting for the Celery worker to respond through Redis..."',
			`{ attempt=0; until kube exec deployment/refill-worker -- ${ projectPath }/www/python/venv/bin/python -m celery --workdir ${ projectPath }/www/python/src --config celeryconfig_toolforge -A refill.tasks inspect --timeout=5 ping > /dev/null 2>&1; do attempt=$((attempt + 1)); if [ "$attempt" -ge 6 ]; then echo "Celery did not respond; inspect the refill-worker logs and Redis connection." >&2; kube get pods >&2; echo "--- ${ projectPath }/refill-worker.err (last 40 lines) ---" >&2; tail -n 40 ${ projectPath }/refill-worker.err >&2; echo "--- ${ projectPath }/refill-worker.out (last 15 lines) ---" >&2; tail -n 15 ${ projectPath }/refill-worker.out >&2; exit 1; fi; sleep 5; done; }`,
			`webservice ${ webserviceType } start`,
			`kube rollout status deployment/${ toolName } --timeout=120s`,
			'echo "Checking the public API..."',
			this.publicApiReadinessCommand( toolName ),
			'echo "ReFill infrastructure recreated."'
		].join( ' && ' );
	}

	toolforgeDeploymentCommand( toolName, webserviceType, projectHome = '/data/project' ) {
		return [
			'set -o pipefail',
			'IFS= read -r redis_password',
			`{ [ "$(id -un)" = "tools.${ toolName }" ] || { echo "Wrong Toolforge account; refusing deployment." >&2; exit 1; }; }`,
			`{ [ "$HOME" = "${ projectHome }/${ toolName }" ] || { echo "Wrong tool home; refusing deployment." >&2; exit 1; }; }`,
			'namespace=$(kubectl config view --minify -o "jsonpath={.contexts[0].context.namespace}")',
			`{ [ "$namespace" = "tool-${ toolName }" ] || { printf "Wrong Kubernetes namespace: expected tool-${ toolName }, got [%s] on %s; refusing deployment.\\n" "$namespace" "$(hostname)" >&2; exit 1; }; }`,
			`kube() { kubectl --namespace=tool-${ toolName } "$@"; }`,
			`( ${ this.removeManagedInfrastructure( toolName, webserviceType ) } ) < /dev/null`,
			'echo "REFILL_DEPLOY_ARCHIVE_READY"',
			this.deploymentCommand(),
			this.rebuildToolforge( toolName, webserviceType )
		].join( ' && ' );
	}

	runDocker( dockerArgs, toolName, webserviceType ) {
		console.log( `> docker ${ dockerArgs.join( ' ' ) }` );
		const result = spawnSync( 'docker', dockerArgs, {
			cwd: this.apiDir,
			stdio: 'inherit',
			env: {
				...process.env,
				TOOLFORGE_TOOL_NAME: toolName,
				TOOLFORGE_PYTHON_IMAGE: `docker-registry.tools.wmflabs.org/toolforge-${ webserviceType.replace( '.', '' ) }-sssd-web:latest`
			}
		} );
		if ( result.error || result.status !== 0 ) {
			const detail = result.error ? result.error.message : `exit code ${ result.status }`;
			this.fail( `Docker command failed: docker ${ dockerArgs.join( ' ' ) } (${ detail }).` );
		}
	}

	buildPythonDependencies( toolName, webserviceType, pythonDir = path.join( this.apiDir, 'www', 'python' ), runDockerCommand = this.runDocker.bind( this ) ) {
		const venvPath = path.join( pythonDir, 'venv' );
		const backupPath = path.join( pythonDir, `.venv-backup-${ process.pid }` );
		const projectPath = `/data/project/${ toolName }`;
		let backedUpVenv = false;

		if ( fs.existsSync( backupPath ) ) {
			this.fail( `Temporary virtual environment backup already exists: ${ backupPath }` );
		}
		if ( fs.existsSync( venvPath ) ) {
			fs.renameSync( venvPath, backupPath );
			backedUpVenv = true;
		}

		try {
			runDockerCommand( [ 'compose', 'build', 'refill-api' ], toolName, webserviceType );
			console.log( `Building the ${ webserviceType } environment for Toolforge tool "${ toolName }"...` );
			runDockerCommand( [
				'compose', 'run', '--rm', 'refill-api', 'bash', '-c',
				`set -eu; venv=${ projectPath }/www/python/venv; ` +
				'if [ -e "$venv" ]; then echo "Remove or move the existing www/python/venv before rebuilding." >&2; exit 1; fi; ' +
				`${ webserviceType } -m venv --copies "$venv"; if [ -L "$venv/lib64" ]; then rm "$venv/lib64"; fi; ` +
				`"$venv/bin/python" -m pip install -r ${ projectPath }/www/python/src/requirements.txt; ` +
				'"$venv/bin/python" -m pip check; "$venv/bin/celery" --version'
			], toolName, webserviceType );
		} catch ( error ) {
			try {
				fs.rmSync( venvPath, { recursive: true, force: true } );
				if ( backedUpVenv ) {
					fs.renameSync( backupPath, venvPath );
				}
			} catch ( restoreError ) {
				throw new Error( `${ error.message }; failed to restore the previous virtual environment: ${ restoreError.message }`, { cause: error } );
			}
			throw error;
		}

		if ( backedUpVenv ) {
			fs.rmSync( backupPath, { recursive: true, force: true } );
		}
	}

	preparePythonDependencies( creds, quickMode, pythonDir = path.join( this.apiDir, 'www', 'python' ), build = this.buildPythonDependencies.bind( this ) ) {
		if ( !quickMode ) {
			build( creds.TOOLFORGE_TOOL_NAME, creds.TOOLFORGE_WEBSERVICE_TYPE, pythonDir );
			return;
		}
		const bin = path.join( pythonDir, 'venv', 'bin' );
		for ( const file of [ 'python', 'celery' ] ) {
			if ( !fs.existsSync( path.join( bin, file ) ) ) {
				this.fail( `Cannot use --quick: local virtual environment is missing ${ file }. Run a normal deployment first.` );
			}
		}
		// A venv older than requirements.txt would upload stale packages (e.g. a kombu that the Toolforge Redis can't run).
		const requirements = path.join( pythonDir, 'src', 'requirements.txt' );
		if ( fs.existsSync( requirements ) &&
			fs.statSync( requirements ).mtimeMs > fs.statSync( path.join( bin, 'python' ) ).mtimeMs ) {
			this.fail( 'Cannot use --quick: requirements.txt is newer than the local virtual environment. Run a normal deployment (without --quick) to rebuild it.' );
		}
		console.log( 'Quick deployment: using the existing local Python environment; skipping Docker.' );
	}

	runBackendSeleniumTests( spawnProcess = spawn, writeLine = ( line ) => console.log( line ) ) {
		return new Promise( ( resolve, reject ) => {
			const child = spawnProcess( process.execPath, [
				this.seleniumRunner, 'run', 'wdio.conf.js', '--spec', 'tests/selenium/specs/backend_api.js', '--logLevel', 'silent'
			], {
				cwd: this.frontendDir,
				env: { ...process.env, REFILL_DEPLOY_TEST_RESULTS: '1' },
				stdio: [ 'ignore', 'pipe', 'pipe' ]
			} );
			const marker = 'REFILL_DEPLOY_TEST_RESULT ';
			let results = 0;
			let failed = false;
			let invalidResult = false;
			const lines = readline.createInterface( { input: child.stdout } );
			lines.on( 'line', ( line ) => {
				const start = line.indexOf( marker );
				if ( start === -1 ) {
					return;
				}
				let result;
				try {
					result = JSON.parse( line.slice( start + marker.length ) );
				} catch ( error ) {
					invalidResult = true;
					return;
				}
				if ( !result || typeof result.title !== 'string' || ![ 'PASS', 'FAIL', 'SKIP' ].includes( result.status ) ) {
					invalidResult = true;
					return;
				}
				results++;
				failed ||= result.status !== 'PASS';
				writeLine( `${ result.status }: ${ result.title }` );
			} );
			child.stderr.resume();
			child.on( 'error', ( error ) => reject( new Error( `Could not start backend Selenium tests: ${ error.message }` ) ) );
			child.on( 'close', ( code ) => {
				if ( invalidResult || results === 0 ) {
					reject( new Error( 'Backend Selenium tests did not report valid results. Run the backend API spec directly for details.' ) );
				} else if ( code !== 0 && !failed ) {
					reject( new Error( 'The backend Selenium runner failed. Run the backend API spec directly for details.' ) );
				} else {
					resolve( code === 0 && !failed ? 0 : ( code || 1 ) );
				}
			} );
		} );
	}
}

if ( require.main === module ) {
	const deploy = new Deploy();
	deploy.execute().catch( ( e ) => {
		console.error( `Error: ${ e.message }` );
		process.exitCode = 1;
	} );
}

module.exports = Deploy;

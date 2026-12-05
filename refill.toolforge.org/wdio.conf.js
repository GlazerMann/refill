exports.config = {
	runner: 'local',
	specs: [
		'./tests/selenium/specs/**/*.js'
	],
	maxInstances: 1,
	capabilities: [ {
		browserName: 'chrome',
		'goog:chromeOptions': {
			args: [ '--headless=new', '--no-sandbox', '--disable-dev-shm-usage' ]
		}
	} ],
	logLevel: 'info',
	bail: 0,
	baseUrl: 'http://localhost:8087',
	waitforTimeout: 10000,
	connectionRetryTimeout: 120000,
	connectionRetryCount: 3,
	framework: 'mocha',
	reporters: [ 'spec' ],
	mochaOpts: {
		ui: 'bdd',
		timeout: 60000
	}
};

if ( process.env.REFILL_DEPLOY_TEST_RESULTS === '1' ) {
	exports.config.afterTest = ( test, context, result ) => {
		const title = context.test.fullTitle();
		const status = result.skipped ? 'SKIP' : result.passed ? 'PASS' : 'FAIL';
		process.stdout.write( '\nREFILL_DEPLOY_TEST_RESULT ' + JSON.stringify( { title, status } ) + '\n' );
	};
}

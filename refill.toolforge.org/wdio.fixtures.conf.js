const { config } = require( './wdio.conf.js' );

exports.config = {
	...config,
	specs: [ ...config.specs, './tests/selenium/fixture-specs/**/*.js' ],
	mochaOpts: {
		...config.mochaOpts,
		grep: '\\[live\\]',
		invert: true
	}
};

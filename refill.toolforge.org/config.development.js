module.exports = {
	publicPath: '/',
	api: process.env.REFILL_API_URL === undefined ?
		'https://novem-test.toolforge.org' : process.env.REFILL_API_URL
};

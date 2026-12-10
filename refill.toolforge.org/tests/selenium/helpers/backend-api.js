const HTTP_STATUS_OK = 200;
const HTTP_STATUS_ACCEPTED = 202;
const HTTP_STATUS_METHOD_NOT_ALLOWED = 405;

async function requestApi( path, method = 'GET', payload ) {
	return browser.execute( async ( requestPath, requestMethod, requestPayload ) => {
		const options = {
			method: requestMethod,
			cache: 'no-store'
		};

		if ( requestPayload !== undefined ) {
			options.headers = { 'Content-Type': 'application/json' };
			options.body = JSON.stringify( requestPayload );
		}

		const response = await fetch( requestPath, options );
		const responseText = await response.text();
		const contentType = response.headers.get( 'content-type' ) || '';

		return {
			status: response.status,
			contentType,
			data: contentType.includes( 'application/json' ) ? JSON.parse( responseText ) : responseText
		};
	}, path, method, payload );
}

async function waitForTaskResult( task ) {
	let response;
	await browser.waitUntil( async () => {
		response = await requestApi(
			'/status/' + task.taskName + '/' + task.taskId
		);
		return response.status === HTTP_STATUS_OK &&
			[ 'SUCCESS', 'FAILURE', 'REVOKED' ].includes( response.data.state );
	}, {
		timeout: 120000,
		interval: 1000,
		timeoutMsg: 'expected the submitted job to reach a terminal state'
	} );

	return response;
}

module.exports = {
	HTTP_STATUS_OK,
	HTTP_STATUS_ACCEPTED,
	HTTP_STATUS_METHOD_NOT_ALLOWED,
	requestApi,
	waitForTaskResult
};

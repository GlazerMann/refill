describe( 'Page title input method', () => {
	it( 'submits only after composition ends and the user presses Enter again', async () => {
		await browser.url( '/' );
		const input = await $( '#page-input' );
		await input.setValue( '日本語' );
		const post = await browser.mock( '**/fixWikipage', { method: 'post' } );
		const preflight = await browser.mock( '**/fixWikipage', { method: 'options' } );
		try {
			preflight.respond( '', {
				statusCode: 204,
				fetchResponse: false,
				headers: {
					'access-control-allow-origin': '*',
					'access-control-allow-methods': 'POST',
					'access-control-allow-headers': 'content-type'
				}
			} );
			post.respond( { message: 'Test submission received' }, {
				statusCode: 400,
				fetchResponse: false,
				headers: { 'access-control-allow-origin': '*' }
			} );
			const submittedBeforeCommit = await browser.execute( async () => {
				const field = document.querySelector( '#page-input' );
				let requests = 0;
				const send = XMLHttpRequest.prototype.send;
				XMLHttpRequest.prototype.send = function ( ...args ) {
					requests++;
					return send.apply( this, args );
				};
				try {
					field.dispatchEvent( new CompositionEvent( 'compositionstart', { bubbles: true } ) );
					field.dispatchEvent( new KeyboardEvent( 'keydown', { key: 'Enter', bubbles: true, isComposing: true } ) );
					field.dispatchEvent( new CompositionEvent( 'compositionend', { bubbles: true } ) );
					field.dispatchEvent( new KeyboardEvent( 'keydown', { key: 'Enter', bubbles: true, keyCode: 229 } ) );
					field.dispatchEvent( new KeyboardEvent( 'keydown', { key: 'Enter', bubbles: true, repeat: true } ) );
					field.dispatchEvent( new KeyboardEvent( 'keyup', { key: 'Enter', bubbles: true } ) );
					await new Promise( ( resolve ) => setTimeout( resolve, 0 ) );
					return requests;
				} finally {
					XMLHttpRequest.prototype.send = send;
				}
			} );
			await expect( submittedBeforeCommit ).toBe( 0 );
			await input.click();
			await browser.keys( 'Enter' );
			await expect( $( '.v-snackbar__content' ) ).toHaveText( 'Test submission received' );
			await expect( post.calls ).toHaveLength( 1 );
		} finally {
			await post.restore();
			await preflight.restore();
		}
	} );
} );

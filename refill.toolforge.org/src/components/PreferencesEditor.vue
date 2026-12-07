<template>
	<v-dialog
		v-model="dialog"
		width="500"
	>
		<v-card>
			<v-toolbar color="primary">
				<v-toolbar-title>{{ msg( 'preferences' ) }}</v-toolbar-title>
			</v-toolbar>
			<v-card-text v-if="!loading">
				<v-checkbox
					id="add-access-dates-checkbox"
					v-model="preferences.addAccessDates"
					:label="msg( 'preferences-addAccessDates' )"
				/>
				<v-select
					id="date-format-en-select"
					v-model="preferences.dateFormat.en"
					:label="msg( 'preferences-dateFormatEn' )"
					:items="enDateFormats"
					variant="underlined"
				/>
				<v-select
					id="interface-language-select"
					v-model="interfaceLanguage"
					:label="msg( 'preferences-interface-language' )"
					:items="languageOptions"
					variant="underlined"
				/>
				<v-alert
					v-if="languageError"
					type="error"
					role="alert">
					{{ languageError }}
				</v-alert>
			</v-card-text>
			<v-progress-linear
				v-else
				color="primary"
				:indeterminate="true" />

			<v-alert
				v-if="error"
				type="error"
				variant="tonal"
				role="alert">
				{{ msg( error ) }}
			</v-alert>
			<v-card-actions>
				<v-btn
					id="save-preferences-btn"
					color="grey-lighten-3"
					variant="flat"
					rounded="lg"
					border
					:disabled="loading"
					@click="save">
					{{ msg( 'preferences-save' ) }}
				</v-btn>
			</v-card-actions>
		</v-card>
	</v-dialog>
</template>

<script>
import { toRaw } from 'vue';
import Store from '../Store';
import { getLanguage, languageOptions, setLanguage } from '../i18n';

// Mirrors the defaults in the API's preferencesModel
const DefaultPreferences = {
	dateFormat: { en: 'mdy' },
	addAccessDates: false
};

export default {
	emits: [ 'language-saved' ],
	data() {
		return {
			dialog: false,
			loading: true,
			preferences: structuredClone( DefaultPreferences ),
			error: null,
			interfaceLanguage: getLanguage(),
			languageOptions,
			languageError: '',
			enDateFormats: [ 'mdy', 'dmy', 'numeric' ]
		};
	},
	methods: {
		// Called by the parent through $refs
		// eslint-disable-next-line vue/no-unused-properties
		show() {
			this.dialog = true;
			this.loadPreferences();
		},
		async save() {
			if ( this.loading ) {
				return;
			}
			this.loading = true;
			this.error = null;
			this.languageError = '';
			try {
				await Store.setItem( 'userpref', toRaw( this.preferences ) );
			} catch ( error ) {
				this.error = 'preferences-save-error';
				this.loading = false;
				return;
			}
			try {
				setLanguage( this.interfaceLanguage );
				this.$emit( 'language-saved', this.interfaceLanguage );
				this.dialog = false;
			} catch ( error ) {
				console.error( error );
				this.languageError = this.msg( 'preferences-interface-language-error' );
			} finally {
				this.loading = false;
			}
		},
		async loadPreferences() {
			this.loading = true;
			this.error = null;
			this.interfaceLanguage = getLanguage();
			this.languageError = '';
			const defaults = structuredClone( DefaultPreferences );
			try {
				const preferences = await Store.getItem( 'userpref' );
				this.preferences = Object.assign( defaults, preferences );
				this.preferences.dateFormat = Object.assign( {}, DefaultPreferences.dateFormat, this.preferences.dateFormat );
			} catch ( error ) {
				this.preferences = defaults;
				this.error = 'preferences-load-error';
			} finally {
				this.loading = false;
			}
		}
	}
};
</script>

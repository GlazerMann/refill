<template>
	<v-dialog
		v-model="dialog"
		width="800px"
	>
		<v-card v-if="error" id="error-details">
			<v-toolbar color="primary">
				<v-toolbar-title>{{ msg( 'error-details' ) }}</v-toolbar-title>
			</v-toolbar>
			<div class="shade">
				{{ msg( 'error-type-' + error.type ) }}
			</div>
			<v-card-text>
				{{ msg( 'error-transform-' + error.transform ) }}
			</v-card-text>
		</v-card>
	</v-dialog>
</template>

<script>
export default {
	props: {
		errors: { type: Array, default: () => [] }
	},
	data() {
		return {
			dialog: false,
			id: false
		};
	},
	computed: {
		error() {
			return this.errors[ this.id ];
		}
	},
	methods: {
		// Called by the parent through $refs
		// eslint-disable-next-line vue/no-unused-properties
		review( id ) {
			if ( this.errors[ id ] ) {
				this.id = id;
				this.dialog = true;
			}
		}
	}
};
</script>

<style lang="scss" scoped>
.shade {
  background: #ffcdd2;
  padding: 16px;
}
</style>

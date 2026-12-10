<template>
	<v-dialog
		v-model="dialog"
		width="850px"
	>
		<v-card v-if="dialog" id="change-details">
			<v-toolbar color="primary">
				<v-toolbar-title>{{ msg( 'report' ) }}</v-toolbar-title>
			</v-toolbar>
			<div class="shade">
				<Change :change="changes[id]" />
			</div>
			<v-card-text>
				<template v-if="intro.linkText">
					{{ intro.before }}<a :href="bugReportUrl">{{ intro.linkText }}</a>{{ intro.after }}
				</template>
				<template v-else>
					{{ intro.before }}
				</template>
				<pre class="pshade">* '''{{ msg( 'report-manual-template-taskname' ) }}''' {{ taskName }}
* '''{{ msg( 'report-manual-template-taskid' ) }}''' {{ taskId }}
* '''{{ msg( 'report-manual-template-changeid' ) }}''' {{ id }}
* '''{{ msg( 'report-manual-template-old' ) }}''' &lt;code&gt;&lt;nowiki&gt;{{ changes[id].old }}&lt;/nowiki&gt;&lt;/code&gt;
* '''{{ msg( 'report-manual-template-new' ) }}''' &lt;code&gt;&lt;nowiki&gt;{{ changes[id].new }}&lt;/nowiki&gt;&lt;/code&gt;</pre>
			</v-card-text>
		</v-card>
	</v-dialog>
</template>

<script>
import Change from './Change';
import { bugReportUrl } from '../links';

// Stands in for $1 so the [$1 link text] part of the message can be found and rendered as a link, without rendering translated text as HTML.
const linkPlaceholder = '\uE000';
const linkPattern = new RegExp( '\\[' + linkPlaceholder + ' ([^\\]]+)\\]' );

export default {
	components: {
		Change
	},
	props: {
		changes: { type: [ Array, Object ], default: undefined },
		taskName: { type: String, default: undefined },
		taskId: { type: String, default: undefined }
	},
	data() {
		return {
			bugReportUrl,
			dialog: false,
			id: false
		};
	},
	computed: {
		// Translations without [$1 link text] show as plain text without a link.
		intro() {
			const text = this.msg( 'report-manual-template-intro', linkPlaceholder );
			const match = text.match( linkPattern );
			if ( !match ) {
				return { before: text };
			}
			return {
				before: text.slice( 0, match.index ),
				linkText: match[ 1 ],
				after: text.slice( match.index + match[ 0 ].length )
			};
		}
	},
	methods: {
		// Called by the parent through $refs
		// eslint-disable-next-line vue/no-unused-properties
		review( id ) {
			this.id = id;
			this.dialog = true;
		}
	}
};
</script>

<style lang="scss">
.shade {
  background: #eee;
  padding: 16px;
}
.pshade {
  overflow-x: scroll;
  padding: 16px;
}
</style>

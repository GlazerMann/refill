# Message files

This directory contains JSON message files named `<language code>.json`. `en.json` contains the source messages, `qqq.json` contains translator documentation, and the other files contain translations. Keep message keys and placeholders consistent across languages.

## Contributing

Translations are handled on [translatewiki.net](https://translatewiki.net/wiki/Special:Translate?group=int-refill). Register there and request translator access to contribute. You can also submit translations via GitHub pull requests or [on-wiki](https://en.wikipedia.org/wiki/User_talk:Zhaofeng_Li/reFill).

## How synchronization works

translatewiki.net imports source messages and exports translations using its [repository management system, RepoNG](https://translatewiki.net/wiki/Repository_management). The export creates Git commits; this repository's history shows commits by `translatewiki.net <l10n-bot@translatewiki.net>` with the subject `Localisation updates from https://translatewiki.net.` Changes to English messages and translator documentation are imported from the repository; changes on translatewiki.net are exported back. Imports and exports are not instantaneous and some imports may require action by a translation administrator.

The configuration is maintained outside this repository:

* The [reFill message group configuration](https://github.com/wikimedia/translatewiki/blob/master/groups/Intuition/refill.yaml) identifies the group as `int-refill`, uses JSON files, and sets `sourcePattern` to `%GROUPROOT%/int-refill/messages/%CODE%.json`. The `refill-` prefix is used for message names on translatewiki.net.
* [RepoNG's repository configuration](https://github.com/wikimedia/translatewiki/blob/master/repoconfig.yaml) includes `int-refill` under `wikimedia-tools` and specifies GitHub URLs for fetching and exporting. The configured URL uses the old `CurbSafeCharmer/refill` name. As checked on 2026-12-06, GitHub's HTTPS API resolves that name to `wikimedia-gadgets/refill`, and both HTTPS Git HEADs matched. The entry specifies no branch or pull-request branch; RepoNG's [commit code](https://github.com/wikimedia/translatewiki/blob/master/repong/src/App/CommitCommand.php) defaults to a direct push to `master`. The SSH export URL is also written with the old name; HTTPS redirection alone does not prove that SSH exports will continue working. Ask translatewiki.net maintainers to confirm and update both URLs if needed.
* The public configuration is mirrored on GitHub; the [translatewiki repository](https://github.com/wikimedia/translatewiki) says changes are hosted in Gerrit. The [project setup guide](https://translatewiki.net/wiki/Setup_of_a_new_project) describes the configuration and access requirements. Contact maintainers via [translatewiki.net support](https://translatewiki.net/wiki/Support) when coordinating changes.

The frontend currently bundles these files with `banana-i18n`: see [`src/main.js`](../refill.toolforge.org/src/main.js). The webpack configuration also defines a `messages` alias pointing here. This is a build-time input, not a directory fetched by the browser at runtime.

## Moving this directory

Moving it to `refill.toolforge.org/messages` is possible, but requires a coordinated cutover with translatewiki.net. Moving it in this repository alone would leave the configured import/export path pointing to the old location; exports could fail or recreate the old directory, and source changes might not be imported. This is a proposed procedure, not a change already made:

1. Contact translatewiki.net maintainers and agree on a cutover. Ask them to pause both imports and exports for `int-refill`, drain or reconcile any pending export, and confirm the target repository and branch and bot access. Don't assume a GitHub redirect proves SSH push access.
2. With synchronization paused, move the entire directory, including `en.json`, `qqq.json`, translations and this README, without changing message keys, JSON file names or JSON contents. Update `require.context` in `src/main.js` and the `messages` alias in `webpack.config.js` to the new location. Update README links as needed and check for additional path references before merging. Coordinate merging the move with the configuration deployment.
3. Have the maintainers change the group `sourcePattern` to `%GROUPROOT%/int-refill/refill.toolforge.org/messages/%CODE%.json` and deploy it. Keep the group ID and message prefix unchanged to preserve the existing translation identities. The RepoNG repository entry identifies the checkout, not the message directory; changing only that entry is insufficient.
4. Before resuming normal operation, verify the deployed configuration and repository revision agree. Have the maintainers perform or monitor an import and an export, checking for errors, missing messages, pending changes and writes to the old directory. Confirm a subsequent bot commit lands in the new directory and that no translations or translator attribution were lost. Build the frontend and check both English and a translated interface, including a translated message and its placeholders.
5. If verification fails, pause synchronization again and coordinate rollback of both the repository move and the deployed path configuration. Reconcile any commits or translations produced during the attempt before resuming. Avoid maintaining two independently writable copies of the messages.

Thank you for your contributions!

# Agent instructions

Rules for AI coding agents working in this repository. Humans are welcome to follow them too. For setup, running the app, and running the tests, see [README.md](README.md), especially its [Docker](README.md#docker) section.

- Use a 1:1 source-file-to-test-file pattern, mirroring source directory structure in tests. Try not to create test files by topic, but rather by the filename of the file tested.
- Use one line per paragraph in comments and README files; avoid excessive line breaks.
- For tests of functions involving wikitext, the test should usually start with an input wikitext string, and usually end with / assert against an expected wikitext string, for readability. Prefer to assert against an entire expected wikitext string instead of asserting small pieces of it.
- When adding or editing i18n messages, update both messages/en.json and messages/qqq.json; do not edit other locale files because a bot updates them.
- When an AI agent generates multiple patches and PRs, prefer many small patches over a few medium or large ones to make human review easier. Prefer to address one issue per patch instead of combining issues in a patch.

## How to write the first commit message in a PR

- AI assistants must not add themselves as `Co-authored-by`; use an `Assisted-By` trailer instead.
- Follow why/what format. For example:
```
PrimaryFileModified: 5-15 word descriptive summary

Why
- Reason or benefit 1
- Reason or benefit 2

What
- Thing changed 1
- Thing changed 2
```
- PrimaryFileModified may be omitted from the commit summary if the patch affects multiple files relatively equally.
- Don't take about tests much. Just mention that you added them in the "what" section.
- Always mention UI changes. The reviewer wants to know exactly how a patch changes the UI.
- If the commit affects wikitext generation, include one illustrative example that has inputWikitext, outputWikitextBeforePatch, and outputWikitextAfterPatch. Try to keep the example small, but have it illustrate every transformation affected by the patch.
- When rebasing a PR or solving a PR merge conflict, prefer a `merge` commit, as opposed to `rebase` and `--force` push. This makes the PR history easier to read.

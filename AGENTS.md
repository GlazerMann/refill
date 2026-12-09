# Agent instructions

Rules for AI coding agents working in this repository. Humans are welcome to follow them too. For setup, running the app, and running the tests, see [README.md](README.md), especially its [Docker](README.md#docker) section.

## Tests

Use a 1:1 source-file-to-test-file pattern, with the test directories mirroring the source directories. Add new tests to the test file that matches the source file under test rather than creating a new standalone test file. For example, tests for `refill-api.toolforge.org/www/python/src/refill/transforms/fillref.py` go in `refill-api.toolforge.org/tests/refill/transforms/test_fillref.py`, and Selenium tests for `refill.toolforge.org/src/pages/Index.vue` go in `refill.toolforge.org/tests/selenium/specs/pages/Index.js`.

In tests of functions that take or return wikitext, put the input and expected output in clearly named `inputWikitext` and `expectedWikitext` variables, so readers can see at a glance what goes in and what should come out.

## Formatting

Write one line per paragraph in code comments, README files, and other documentation. Don't hard-wrap prose with extra line breaks.

## Internationalization

When adding or editing an interface message, update both `messages/en.json` and `messages/qqq.json` (the message documentation). Don't edit the other locale files in `messages/`; a bot updates them from translatewiki.net.

## Patches and pull requests

When generating several changes, prefer many small patches and pull requests over a few medium or large ones, so that each one is easy for a human to review.

## Commit messages

Don't add yourself as a `Co-authored-by` trailer. Use an `Assisted-By` trailer naming the tool and model instead, for example `Assisted-By: Claude Opus 5.5 <noreply@anthropic.com>`.

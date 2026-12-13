# Deep validation

Use **Actions → Deep validation → Run workflow** on a trusted branch before a deployment or a dependency upgrade. The manual workflow must first be present on the repository's default branch. It has one job, a 60-minute limit, read-only repository access and no deployment credentials. It never edits a wiki or deploys a build.

The run checks the Pipenv export, builds an isolated Python environment in the Toolforge image and checks 300 generated articles twice. A real threaded Celery worker uses a disposable Redis 6.0.16 service. Flask's test client submits articles, follows returned status links and verifies output, overlapping work, stalled lookups, failure recovery and workload limits. The largest workload runs twice. Elapsed times and process peak memory are diagnostics because runner performance varies.

The browser tests serve the production bundle locally, intercept API traffic and check the submission and result screens in Chromium and Firefox. The bulk article and worker tests use local metadata. Normal live Selenium tests are unchanged.

Extended Ruff results, dependency audits and live lookups are advisory. Clear the **live** checkbox to skip Citoid, DOI and PubMed. Review the summary and logs for unavailable services or provider changes. A failed or skipped required check fails the final step. Diagnostic artifacts expire after seven days.

## Reproducing a failure

Run from the repository root in a disposable Python 3.13 environment. Use the same dependency versions as the workflow. Hypothesis prints a minimized example and reproduction data on failure.

```bash
export PYTHONPATH="$PWD/refill-api.toolforge.org/www/python/src"
export PYWIKIBOT_NO_USER_CONFIG=2
python -m pip install -r "$PYTHONPATH/requirements.txt" hypothesis==6.173.2
python ci/deep/test_articles.py
```

For worker tests, start a fresh disposable Redis instance in a second terminal with `docker run --rm -p 127.0.0.1:16380:6379 redis:6.0.16`. Run `python ci/deep/test_worker.py` in the first terminal. The worker logs one deliberate task failure during the recovery test. Stop the disposable container when finished.

For the frontend, run `(cd refill.toolforge.org && npm ci && npm run build)` with Node 26. Install `playwright==1.66.0` with pip and run `python -m playwright install --with-deps chromium firefox`, then `python ci/deep/test_build.py`. Set `CHROME_BIN` to use an existing Chromium executable.

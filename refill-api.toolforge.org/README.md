## Back end (https://refill-api.toolforge.org/)

The "scheduler": The ReFill API is a REST API running in Flask, a Python framework. It creates workers (see below).

The "worker": Python code that uses [Celery](https://github.com/celery/celery) and Redis to store and execute asynchronous jobs. The jobs get information about how to parse each URL from Wikimedia's Citoid API (https://en.wikipedia.org/api/rest_v1/data/citation), which uses Zotero.

Kubernetes is used in production to spawn multiple processes: one for the scheduler and one for the worker. See worker-deployment.yml.

### Architecture

See [ARCHITECTURE.md](ARCHITECTURE.md)

### Build Python dependencies for deployment

The local Docker image uses the selected Toolforge Python webservice image. The
repository is mounted at the same path as the selected Toolforge tool's home,
so Python writes the virtual environment directly to `www/python/venv` and its
libraries to `www/python/venv/lib/python3.13/site-packages`. The deployment
script passes `TOOLFORGE_TOOL_NAME` from its credentials into Docker Compose.
This matters because venv activation and executable scripts contain absolute
paths: a `novem-test` deployment must be built under
`/data/project/novem-test`, not `/data/project/refill-api`.

To manually build the current Python 3.13 environment for the production tool
from the repository root, run:

```powershell
cd refill-api.toolforge.org
docker compose build refill-api
docker compose run --rm refill-api bash -c 'set -eu; venv=/data/project/refill-api/www/python/venv; if [ -e "$venv" ]; then echo "Remove or move the existing www/python/venv before rebuilding." >&2; exit 1; fi; python3.13 -m venv --copies "$venv"; rm "$venv/lib64"; "$venv/bin/python" -m pip install -r /data/project/refill-api/www/python/src/requirements.txt; "$venv/bin/python" -m pip check; "$venv/bin/celery" --version'
```

The requirements file is exported from `Pipfile.lock` with
`pipenv requirements`, and both the `Pipfile` and the requirements target
Python 3.13. To update dependencies, regenerate them in a Python 3.13
environment (for example, in the Docker image) with `pipenv lock` followed by
`pipenv requirements > requirements.txt`.

The environment uses copied interpreters and omits the redundant `lib64`
symlink so it can be archived on Windows. The deploy script restores executable
permissions on its commands after upload. The environment is ignored by Git
but included in deployment. When running the Docker commands manually, move or
remove an existing `www/python/venv` before rebuilding; the deploy script does
this automatically.

### Testing locally

With Docker and Docker Compose installed, run the same Python 3.13 unit tests
and linters as CI from the repository root. These commands create temporary
environments inside containers and do not modify the deployment venv.

```powershell
cd refill-api.toolforge.org
docker compose build refill-api
docker compose run --rm -T refill-api bash -c 'set -eu; python3.13 -m venv /tmp/refill-test-env; /tmp/refill-test-env/bin/python -m pip install -r www/python/src/requirements.txt; export PYWIKIBOT_NO_USER_CONFIG=2 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$PWD/www/python/src"; status=0; /tmp/refill-test-env/bin/python -m unittest discover -s www/python/src -t www/python/src || status=1; /tmp/refill-test-env/bin/python -m unittest discover -s tests -t . || status=1; exit "$status"'
docker compose run --rm -T refill-api bash -c 'set -eu; python3.13 -m venv /tmp/refill-lint-env; /tmp/refill-lint-env/bin/python -m pip install tox==3.28.0; export PATH="/tmp/refill-lint-env/bin:$PATH"; tox --workdir /tmp/refill-tox -v'
```

The unit tests do not require a running local API or Redis. Existing test or
lint failures cause the corresponding command and CI job to fail.
Backend tests under `tests/` mirror the source package directories; both they
and the existing tests under `www/python/src/` run in CI.
Keep the empty `__init__.py` files in the test directories: Python 3.13's
unittest discovery requires them to find the nested tests.

Failed tasks report `info.error.code` and `info.error.type` on both status endpoints when an exception is available. The codes `redirect`, `missing-page`, and `unexpected` distinguish common page errors from other failures. Exception messages and tracebacks remain in worker logs rather than being returned by the API; use the task ID to locate them.

### How to deploy

Copy `refill-api.toolforge.org/scripts/credentials.example.txt` to
`refill-api.toolforge.org/scripts/credentials.txt` and fill in the SSH
settings, the desired `TOOLFORGE_TOOL_NAME` (for example `novem-test`),
`TOOLFORGE_WEBSERVICE_TYPE=python3.13` and a strong `REDIS_PASSWORD`. Keep the
credentials file private; it is excluded from the upload. Then run:

```
cd refill-api.toolforge.org
node scripts/deploy.js
```

The script prompts for the SSH key passphrase before building or archiving, so
no further input is needed during deployment. To skip Docker and deploy the
existing local files instead, run `node scripts/deploy.js --quick`. The local
`www/python/venv` must already be complete and built for the selected tool
name and Python version; `--quick` does not rebuild or verify its dependencies.
Use a normal deployment after changing those settings or dependencies.
`--dry-run` does not prompt, run Docker, or make remote changes.

The deployment script verifies the tool account, its home directory and the
current Kubernetes namespace before making changes. It lists deployments and
jobs, checks ownership labels for the resources it manages, then stops the
webservice and deletes only the `refill-worker` and `redis` jobs before
replacing files. It deletes and recreates `REDIS_PASSWORD`,
`CELERY_CONFIG_MODULE` and `REFILL_TOOL_NAME`, then recreates Redis, the worker
and the webservice. The Celery queue is `refill-<tool name>`. Other jobs and
environment variables are not reset. This
causes downtime, interrupts active jobs, and discards Redis's queued tasks and
stored results. The script waits for the pods to stop before replacing files,
checks the recreated deployments, pings Celery through Redis, and retries the
public API readiness check while it starts. If a step fails, the deployment
stops; inspect its error and the Toolforge logs before retrying.

Finally, the script runs `backend_api.js` against both `refill-api` and
`novem-test`, printing each test's result. It runs the whole file even if tests
fail; failures set a nonzero exit code and do not roll back the deployment.
The tests submit jobs and may fetch external pages, but do not save wiki edits.
Install the frontend dependencies with `npm ci` in `refill.toolforge.org` and
have Chrome available before deploying. For full failure details, run:

```
cd refill.toolforge.org
npx wdio run wdio.conf.js --spec tests/selenium/specs/backend_api.js
```

The script does not delete legacy deployments it did not create. In particular,
the existing `refill-api-worker` and `refill-api-scheduler` deployments use
shared Redis and need a separate migration before deploying to `refill-api`;
the script refuses to proceed while those legacy deployments exist. Switching
to the private Redis setup also changes where task results are stored, so old
results will not be available through the new backend.

The script replaces the tool's unprotected home-directory files, including the
Python environment; this can remove other unprotected files as well. Other
ignored files are still included in the upload and may be publicly readable.
Before creating the upload archive or connecting to Toolforge, it builds the
Python environment with Docker. An existing local `www/python/venv` is
temporarily moved aside during the rebuild, restored if the Docker step fails,
and replaced by the newly built environment on success. Docker with Compose is
required for a normal deployment; `--dry-run` skips the build and remote changes.
The tool name determines the Docker mount and venv paths. The selected
webservice type also selects the worker image, Python executable, and matching
Toolforge Docker image. The dependencies in `requirements.txt` are pinned for
Python 3.13, so use a `python3.13` webservice type.

### Isolated novem-test worker (manual setup)

The test tool uses its own password-protected Redis service and the
`refill-novem-test` queue. These commands are only for `novem-test`; do not
run them as `refill-api`. As `tools.novem-test`, create Redis once:

```bash
toolforge envvars create REDIS_PASSWORD
toolforge jobs run --image tool-containers/redis:latest --command server --continuous --emails none --port 6379 redis
```

Choose a strong password when prompted and do not share it. After deploying
the application, select the test Celery configuration and start its worker:

```bash
toolforge envvars create CELERY_CONFIG_MODULE celeryconfig_novem
webservice python3.13 restart
toolforge jobs run --image python3.13 --command '/data/project/novem-test/www/python/venv/bin/python -m celery --workdir /data/project/novem-test/www/python/src --config celeryconfig_novem -A refill.tasks worker -Q refill-novem-test --loglevel=INFO' --continuous --emails none refill-worker
```

For a manual file deployment without the automated rebuild, restart the
webservice and worker:

```bash
webservice python3.13 restart
toolforge jobs restart refill-worker
```

Do not run `restart.sh` on the test tool: its Kubernetes configuration targets
production.

### How to set up ToolForge from scratch again

- Copy over the folder structure and settings files located in this repo's /refill-api.toolforge.org/ directory.
- The deploy script above does not migrate production's legacy worker and
  scheduler; production still requires a separate migration.
- SSH into ToolForge and run the following commands to start the webserver:

```
ssh login.toolforge.org
become refill-api
webservice python3.13 start
./restart.sh
```

### How to restart if it gets stuck

```
ssh login.toolforge.org
become refill-api
webservice restart
./restart.sh
```

### Troubleshooting

#### `webservice status` says stopped, but `webservice python3.13 start` says the job is already running

This has occurred on `novem-test` even though its webservice was running.
Check the status with the webservice type specified, and inspect the jobs and
Kubernetes resources as `tools.novem-test`:

```bash
webservice python3.13 status
toolforge jobs list
kubectl get all -o wide
```

In the observed case, the typed status reported the webservice running and
the `novem-test` deployment and pod were ready. `redis` and `refill-worker`
are separate jobs; do not delete them to resolve this status mismatch. Check
that `https://novem-test.toolforge.org/` responds as well. If a restart is
needed after deployment, use `webservice python3.13 restart`, then check the
typed status and API again.

`webservice restart` without a type requires a `service.template` specifying
the type; otherwise use `webservice python3.13 restart` for this legacy service.
The reason untyped status returned a
different result in this case has not been established.

### Dependencies

* TODO

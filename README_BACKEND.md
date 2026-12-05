## Back end (https://refill-api.toolforge.org/)

The "scheduler": The ReFill API is a REST API running in Flask, a Python framework. It creates workers (see below).

The "worker": Python code that uses [Celery](https://github.com/celery/celery) and Redis to store and execute asynchronous jobs. The jobs get information about how to parse each URL from Wikimedia's Citoid API (https://en.wikipedia.org/api/rest_v1/data/citation), which uses Zotero.

Kubernetes is used in production to spawn multiple processes: one for the scheduler and one for the worker. See worker-deployment.yml.

### Architecture

See [README_BACKEND_ARCHITECTURE.md](README_BACKEND_ARCHITECTURE.md)

### Build Python dependencies for deployment

The local Docker image uses the Toolforge Python 3.7 webservice image. The
repository is mounted at the same path as the selected Toolforge tool's home,
so Python writes the virtual environment directly to `www/python/venv` and its
libraries to `www/python/venv/lib/python3.7/site-packages`. The deployment
script passes `TOOLFORGE_TOOL_NAME` from its credentials into Docker Compose.
This matters because venv activation and executable scripts contain absolute
paths: a `novem-test` deployment must be built under
`/data/project/novem-test`, not `/data/project/refill-api`.

To manually build for the production tool from the repository root, run:

```powershell
cd refill-api.toolforge.org
docker compose build refill-api
docker compose run --rm refill-api bash -c 'set -eu; venv=/data/project/refill-api/www/python/venv; if [ -e "$venv" ]; then echo "Remove or move the existing www/python/venv before rebuilding." >&2; exit 1; fi; python3.7 -m venv --copies "$venv"; rm "$venv/lib64"; "$venv/bin/python" -m pip install -r /data/project/refill-api/www/python/src/requirements.txt; "$venv/bin/python" -m pip check; "$venv/bin/celery" --version'
```

The requirements file was exported from `Pipfile.lock`, with additional Python
3.7-only dependency pins matching the production snapshot. The `Pipfile`
itself specifies Python 3.8, so do not run `pipenv sync` against it for this
Python 3.7 build. The root `requirements.txt` is an older, different set of
versions. Preserve the Python 3.7 pins when regenerating the requirements.

The environment uses copied interpreters and omits the redundant `lib64`
symlink so it can be archived on Windows. The deploy script restores executable
permissions on its commands after upload. The environment is ignored by Git
but included in deployment. When running the Docker commands manually, move or
remove an existing `www/python/venv` before rebuilding; the deploy script does
this automatically.

### How to deploy

Copy `refill-api.toolforge.org/scripts/credentials.example.txt` to
`refill-api.toolforge.org/scripts/credentials.txt` and fill it in. Then run:

```
cd refill-api.toolforge.org
node scripts/deploy.js
```

The deployment script replaces the tool's unprotected home-directory files,
including the Python environment. Before creating the upload archive or
connecting to Toolforge, it runs the Docker build and Python 3.7 environment
installation commands described above. An existing local `www/python/venv` is
temporarily moved aside during the rebuild, restored if the Docker step fails,
and replaced by the newly built environment on success. Docker with Compose is
therefore required for a normal deployment; `--dry-run` skips the Docker build.
The deployment tool name determines the Docker mount and venv paths, so the
generated absolute paths remain valid when deploying to `novem-test`.

TODO - need to run restart.sh, which restarts the celery workers

TODO - restart the webserver using `webserver restart`

### Isolated novem-test worker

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
webservice python3.7 restart
toolforge jobs run --image python3.7 --command '/data/project/novem-test/www/python/venv/bin/python -m celery --workdir /data/project/novem-test/www/python/src --config celeryconfig_novem -A refill.tasks worker -Q refill-novem-test --loglevel=INFO' --continuous --emails none refill-worker
```

The environment variables and jobs persist between deployments. After a later
deployment, restart the webservice and worker:

```bash
webservice python3.7 restart
toolforge jobs restart refill-worker
```

Do not run `restart.sh` on the test tool: its Kubernetes configuration targets
production.

### How to set up ToolForge from scratch again

- Copy over the folder structure and settings files located in this repo's /refill-api.toolforge.org/ directory.
- Follow the "How to deploy" directions above.
- SSH into ToolForge and run the following commands to start the webserver:

```
ssh login.toolforge.org
become refill-api
webservice python3.7 start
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

#### `webservice status` says stopped, but `webservice python3.7 start` says the job is already running

This has occurred on `novem-test` even though its webservice was running.
Check the status with the webservice type specified, and inspect the jobs and
Kubernetes resources as `tools.novem-test`:

```bash
webservice python3.7 status
toolforge jobs list
kubectl get all -o wide
```

In the observed case, the typed status reported the webservice running and
the `novem-test` deployment and pod were ready. `redis` and `refill-worker`
are separate jobs; do not delete them to resolve this status mismatch. Check
that `https://novem-test.toolforge.org/` responds as well. If a restart is
needed after deployment, use `webservice python3.7 restart`, then check the
typed status and API again.

`webservice restart` without a type requires a `service.template` specifying
the type; otherwise use `webservice python3.7 restart` for this legacy service.
Python 3.7 is deprecated on Toolforge. The reason untyped status returned a
different result in this case has not been established.

### Dependencies

* TODO

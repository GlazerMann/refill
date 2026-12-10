# reFill

**reFill** fixes [bare URLs](https://en.wikipedia.org/wiki/Wikipedia:Bare_URLs) in Wikipedia articles. In other words, it turns refs that look like this...

```
<ref>https://www.bbc.com/culture/article/20260403-the-best-tv-shows-of-2026</ref>
```

into refs that look like this:

```
<ref>{{Cite web|url=https://www.bbc.com/culture/article/20260403-the-best-tv-shows-of-2026|title=10 of the best TV shows of 2026 so far|date=April 7, 2026|website=www.bbc.com}}</ref>
```

ReFill does everything except publish the edit, including setting up an on-wiki diff of the edit for you to review. It is up to you, the user, to check the diff and make sure that the generated citation templates are accurate.

* [Documentation for users](https://en.wikipedia.org/wiki/Wikipedia:ReFill)
* [File bugs and feature requests on Phabricator](https://phabricator.wikimedia.org/maniphest/task/create/?projects=Tool-refill)
* [Talk page](https://en.wikipedia.org/wiki/Wikipedia_talk:ReFill)
* [Discord channel](https://discord.com/channels/221049808784326656/1123258346045198366)
* [User script](https://en.wikipedia.org/wiki/User:Novem_Linguae/Scripts/ReFillLink.js) - adds a "Refill" link to the "More" menu on Wikipedia

## Front end (https://refill.toolforge.org/)

See [refill.toolforge.org/README.md](refill.toolforge.org/README.md)

## Back end (https://refill-api.toolforge.org/)

See [refill-api.toolforge.org/README.md](refill-api.toolforge.org/README.md)

## Deploy both

Run `node deployAll.js` from the repository root to deploy the backend first and then the frontend. Each script prompts for its SSH key passphrase; if either fails, deployment stops. Configure credentials for both scripts as described in their READMEs. To use deployment options, run the individual scripts instead.

## Docker

Run `docker compose up --build --wait` from the repository root to start the frontend at http://localhost:8087/ and the backend at http://localhost:5000/. The stack uses Python 3.13, a Celery worker, and Redis 6.0. It needs internet access to fetch wiki pages and citation metadata. Ports are bound to localhost; this setup is intended for local development and testing, not production. It does not hot reload, so needs to be rebuilt if any files change.

To run the Selenium tests, install Node.js 26 and Chrome, then run `npm ci` and `npm test` in `refill.toolforge.org`. The Docker frontend is configured to call the local backend. Stop the stack with `docker compose down`.

To run the fixture-backed Selenium suite, run `npm ci` and `npm run test:selenium:fixtures` in `refill.toolforge.org`. Install Docker with Compose, Node.js 26, and Chrome. The command starts and stops its own Compose stack and needs localhost ports 5000 and 8087 free. The worker uses fixed wiki and citation responses. GitHub Actions runs this suite in a separate workflow on pull requests and pushes to master. The existing live Selenium workflow still runs alongside it.

## Links

* Documentation for developers:
    * This README.md
    * [README_OLD.md](README_OLD.md)
    * https://en.wikipedia.org/wiki/Wikipedia:ReFill/technical
    * https://en.wikipedia.org/wiki/Wikipedia:Refill/Windows
    * https://en.wikipedia.org/wiki/User:Curb_Safe_Charmer/Refilldev
    * https://en.wikipedia.org/wiki/Wikipedia:Refill/restart
* Other GitHubs:
    * https://github.com/theresnotime/refill
    * https://github.com/zhaofengli/refill-labsconf
    * https://github.com/refill-ng/refill-labsconf
    * https://github.com/theresnotime/refill-labsconf
* Other Toolforges:
    * https://toolsadmin.wikimedia.org/tools/id/refill-api-test
    * https://toolsadmin.wikimedia.org/tools/id/refill-tnt

There is documentation for developers scattered in several different places. We are working on consolidating the most important and up-to-date info from these docs into this one README file.

## History

- Original author was Zhaofeng Li.
- Maintainers over the years have been Curb Safe Charmer, TheresNoTime, and Novem Linguae.
- Front end
    - Begins in 2014 in the git `labs-stable` branch.
    - Was originally PHP and Twig as the front end
    - Vue got added as an experimental second front end
    - Switched to Vue exclusively to reduce maintenance burden in the 2020s at some point.
- Back end
    - Begins in 2019 in the `master` branch.

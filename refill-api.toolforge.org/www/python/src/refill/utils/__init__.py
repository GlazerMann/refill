# isort: skip_file
# Utils must be loaded before Parser, which imports it from this package.
from .utils import Utils  # noqa: F401
from .parser import Parser  # noqa: F401
from .errors import (  # noqa: F401
    NotFoundError,
    NoTitleError,
    ErrorPageError,
    HomepageRedirectError,
    UnknownError,
)

import functools

from requests import Session

from .archivepolicy import reject_deprecated_archive

from .useragent import USER_AGENT  # noqa: E402


class ArchiveAwareSession(Session):
    def send(self, request, **kwargs):
        reject_deprecated_archive(request.url)
        return super().send(request, **kwargs)


session = ArchiveAwareSession()
session.headers["User-Agent"] = USER_AGENT

# Ugly hack to set default timeouts
# https://stackoverflow.com/a/55841818
for method in ("get", "options", "head", "post", "put", "patch", "delete"):
    setattr(
        session, method, functools.partial(getattr(session, method), timeout=(5, 10))
    )

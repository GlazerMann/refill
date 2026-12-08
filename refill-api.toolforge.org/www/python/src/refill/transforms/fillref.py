# TODO: dead code. remove unused imports (re, urlparse, Citation)?
import re  # noqa: F401
import time
from concurrent.futures import TimeoutError as FuturesTimeoutError
from concurrent.futures import as_completed
from datetime import date
from urllib.parse import urlparse  # noqa: F401

from ..dataparsers import DefaultChain
from ..formatters import CiteTemplate
from ..models import Citation  # noqa: F401
from ..utils import NoTitleError, Parser
from ..utils.archivepolicy import DeprecatedArchiveError, is_deprecated_archive
from .transform import Transform

# Upper bound for fetching every reference of a page
FILL_TIMEOUT_SECONDS = 180


class FillRef(Transform):
    def __init__(self, ctx=None):
        super().__init__(ctx)
        self.formatter = CiteTemplate(ctx=ctx)

    def apply(self, wikicode):
        tags = wikicode.filter_tags()

        futures = {}

        refCount = 0
        completeCount = 0
        processedCount = 0
        errored = False

        self._ctx.reportProgress("SCANNING", 0, {})
        for tag in tags:
            if tag.tag != "ref" or tag.self_closing or not tag.contents:
                continue

            # Check even references that Parser cannot safely rewrite, such as
            # existing citation templates with archive-url or other parameters.
            if any(
                is_deprecated_archive(link.url)
                for link in tag.contents.ifilter_external_links()
            ):
                errored = True
                errorId = self._ctx.reportError(
                    {"type": DeprecatedArchiveError.__name__}
                )
                tag.contents = "RFLe%dLFR" % errorId + str(tag.contents)
                continue

            if "Retrieved" in tag.contents:
                # Do not touch such citations
                continue

            citation = Parser.parse(tag.contents)
            if not citation:
                continue

            refCount += 1

            futures[self._ctx.executor.submit(self._fulfill, citation, tag)] = tag

        deadline = time.monotonic() + FILL_TIMEOUT_SECONDS
        try:
            for future in as_completed(
                futures, timeout=max(0, deadline - time.monotonic())
            ):
                completeCount, errored = self._collect(future, completeCount, errored)
                processedCount += 1
                self._reportFetchProgress(processedCount, refCount, completeCount)
        except FuturesTimeoutError:
            # One hung fetch must not stall the whole job; give up on the rest.
            for future, tag in futures.items():
                if future.done():
                    continue
                future.cancel()
                errored = True
                errorId = self._ctx.reportError(
                    {
                        "type": "TimeoutError",
                        "message": "Timed out after %d seconds" % FILL_TIMEOUT_SECONDS,
                    }
                )
                tag.contents = "RFLe%dLFR" % errorId + str(tag.contents)
                processedCount += 1
            self._reportFetchProgress(processedCount, refCount, completeCount)

        if not errored:
            linkrot_templates = [
                "bare",
                "bare links",
                "barelinks",
                "bare url",
                "bare references",
                "bare refs",
                "bare urls",
                "cleanup link rot",
                "cleanup link-rot",
                "cleanup-link-rot",
                "cleanup-linkrot",
                "link rot",
                "linkrot",
                "cleanup-bare urls",
            ]
            for template in wikicode.ifilter_templates():
                if template.name.lower() in linkrot_templates:
                    wikicode.remove(template)

        return wikicode

    def _reportFetchProgress(self, processedCount, refCount, completeCount):
        self._ctx.reportProgress(
            "FETCHING",
            processedCount / refCount,
            {
                "count": completeCount,
            },
        )

    def _collect(self, future, completeCount, errored):
        """Record the outcome of one finished reference"""
        try:
            result = future.result()
            if result["successful"]:
                completeCount += 1
                changeId = self._ctx.reportChange(result["change"])

                changeMarker = "RFLc%dLFR" % changeId
                result["tag"].contents = changeMarker + str(result["tag"].contents)
            else:
                errored = True
                # TODO: possible bug. str(__traceback__) gives "None" or "<traceback object at ...>" rather than a real traceback. investigate and fix?
                errorId = self._ctx.reportError(
                    {
                        "type": type(result["error"]).__name__,
                        "traceback": str(result["error"].__traceback__),
                    }
                )

                errorMarker = "RFLe%dLFR" % errorId
                result["tag"].contents = errorMarker + str(result["tag"].contents)
        except Exception as e:
            # TODO: possible bug. this error has no "traceback" field and no error marker is added to the tag, so the frontend can't show a red icon for it. investigate and fix?
            errored = True
            errorId = self._ctx.reportError(
                {
                    "type": "unknown",
                    "message": str(e),
                }
            )
        return completeCount, errored

    def _fulfill(self, citation, tag):
        url = citation.url
        err = None

        citation.freezeOriginal()

        # TODO: possible bug. result of time.time() is discarded; looks like leftover timing code. investigate and fix?
        time.time()
        for p in DefaultChain:
            try:
                p.apply(citation)
            except Exception as e:
                err = e
                break

        # TODO: possible bug. result of time.time() is discarded; looks like leftover timing code. investigate and fix?
        time.time()

        if err:
            return {
                "successful": False,
                "tag": tag,
                "error": err,
            }
        elif "url" in citation and "title" in citation:
            if self._ctx.getPreference("addAccessDates", False):
                citation.accessdate = date.today()

            old = tag.contents
            new = self.formatter.format(citation)
            tag.contents = new
            change = {
                "old": str(old),
                "new": str(new),
                "meta": {
                    "type": citation.type,
                },
            }
            return {
                "successful": True,
                "tag": tag,
                "change": change,
            }
        else:
            return {
                "successful": False,
                "tag": tag,
                "error": NoTitleError(url),
            }

        # TODO: possible bug. unreachable, every branch above returns. investigate and fix?
        return False

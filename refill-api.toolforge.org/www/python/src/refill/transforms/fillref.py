import traceback
from concurrent.futures import TimeoutError as FuturesTimeoutError
from concurrent.futures import as_completed
from datetime import date

from requests import RequestException

from ..dataparsers import (
    DOI,
    JSTOR,
    NCBI,
    RIS,
    ArchiveIs,
    ArXiv,
    BadAuthors,
    BadDates,
    Citoid,
    DefaultChain,
    ParseSpecial,
    Title,
)
from ..formatters import CiteTemplate
from ..utils import NoTitleError, Parser
from ..utils.errors import MissingArchiveDateError, MissingPdfTitleError
from .transform import Transform

OPTIONAL_PARSERS = (
    DOI,
    NCBI,
    JSTOR,
    RIS,
    Citoid,
    ArchiveIs,
    ArXiv,
    BadAuthors,
    BadDates,
    ParseSpecial,
    Title,
)
FILL_TIMEOUT_SECONDS = 180
LINKROT_TEMPLATES = {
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
}


class FillRef(Transform):
    def __init__(self, ctx=None):
        super().__init__(ctx)
        self.formatter = CiteTemplate(ctx=ctx)
        self.changed_count = 0

    def apply(self, wikicode):
        self._ctx.reportProgress("SCANNING", 0, {})
        self.changed_count = 0
        pending = {}
        for tag in wikicode.filter_tags():
            if str(tag.tag).lower() != "ref" or tag.self_closing or not tag.contents:
                continue
            if "Retrieved" in tag.contents:
                continue
            try:
                citation = Parser.parse(tag.contents)
            except (TypeError, ValueError) as error:
                self._record_error(error, tag)
                continue
            if citation:
                pending[self._ctx.executor.submit(self._fulfill, citation)] = tag

        total = len(pending)
        try:
            for future in as_completed(pending, timeout=FILL_TIMEOUT_SECONDS):
                self._collect(future, pending.pop(future))
                self._report_fetch_progress(len(pending), total)
        except FuturesTimeoutError:
            for future, tag in pending.items():
                if future.done():
                    self._collect(future, tag)
                else:
                    future.cancel()
                    self._record_error(TimeoutError("Citation fetch timed out"), tag)
            self._report_fetch_progress(0, total)

        return wikicode

    def _collect(self, future, tag):
        try:
            result = future.result()
        except Exception as error:
            self._record_error(error, tag)
        else:
            if result["successful"]:
                change = result["change"]
                change["old"] = str(tag.contents)
                change_id = self._ctx.reportChange(change)
                tag.contents = f'RFLc{change_id}LFR{change["new"]}'
                self.changed_count += 1
            else:
                self._record_error(result["error"], tag)

    def _report_fetch_progress(self, remaining, total):
        self._ctx.reportProgress(
            "FETCHING", (total - remaining) / total, {"count": self.changed_count}
        )

    def finalize(self, wikicode):
        # Check the finished page after the external-link and second merge passes.
        if not self.changed_count or self._ctx.errors:
            return
        if any(
            not link.title for link in wikicode.ifilter_external_links(recursive=False)
        ):
            return
        for tag in wikicode.ifilter_tags():
            if str(tag.tag).lower() != "ref" or tag.self_closing or not tag.contents:
                continue
            if self._has_unresolved_url(tag.contents):
                return
        for template in wikicode.filter_templates(recursive=False):
            if str(template.name).strip().lower() in LINKROT_TEMPLATES:
                wikicode.remove(template)

    @staticmethod
    def _has_unresolved_url(contents):
        titled_citations = set()
        for template in contents.ifilter_templates():
            name = str(template.name).strip().lower()
            is_citation = name == "citation" or name.startswith("cite ")
            if is_citation and template.has("title", ignore_empty=True):
                titled_citations.add(id(template))
            elif template.has("url", ignore_empty=True):
                return True

        # Check links in skipped templates and markup as well as bare links.
        return any(
            id(contents.get_parent(link)) not in titled_citations
            for link in contents.ifilter_external_links()
        )

    def _record_error(self, error, tag):
        self._ctx.logging.debug(
            "Reference %s at %s",
            type(error).__name__,
            "".join(traceback.format_tb(error.__traceback__)),
        )
        error_id = self._ctx.reportError({"type": type(error).__name__})
        tag.contents = f"RFLe{error_id}LFR{tag.contents}"

    def _fulfill(self, citation):
        original_title = citation.title
        citation.freezeOriginal()
        for parser in DefaultChain:
            if isinstance(parser, OPTIONAL_PARSERS):
                enriched = citation.copy_for_enrichment()
                try:
                    parser.apply(enriched)
                except (RequestException, IndexError, KeyError, TypeError, ValueError):
                    continue
                citation = enriched
            else:
                try:
                    parser.apply(citation)
                except Exception as error:
                    return {"successful": False, "error": error}

        pdf_urls = citation.raw.get("pdf_urls", ())
        if pdf_urls and original_title:
            citation.title = original_title

        usable = "title" in citation and citation.isLocatable()
        if not usable:
            error = MissingPdfTitleError if citation.url in pdf_urls else NoTitleError
            return {"successful": False, "error": error(citation.url)}
        if "archiveurl" in citation and "archivedate" not in citation:
            return {"successful": False, "error": MissingArchiveDateError(citation.url)}

        downloaded = citation.raw.get("downloaded")
        if (
            self._ctx.getPreference("addAccessDates", False)
            and downloaded is not None
            and "url" in citation
            and citation.url in (citation.raw["downloaded_source_url"], downloaded.url)
        ):
            citation.accessdate = date.today()

        return {
            "successful": True,
            "change": {
                "new": self.formatter.format(citation),
                "meta": {"type": citation.type},
            },
        }

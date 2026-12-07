from concurrent.futures import as_completed

from ..dataparsers import DefaultChain
from ..models import Citation
from .transform import Transform


class FillExternal(Transform):
    def __init__(self, ctx=None):
        super().__init__(ctx)

    def apply(self, wikicode):
        self._ctx.reportProgress("SCANNING", 0, {})
        pending = {
            self._ctx.executor.submit(self._fulfill, str(link.url)): link
            for link in wikicode.ifilter_external_links(recursive=False)
            if not link.title
        }
        for index, future in enumerate(as_completed(pending), 1):
            try:
                title = future.result()
            except Exception as error:
                self._ctx.reportError({"type": type(error).__name__})
            else:
                if title:
                    link = pending[future]
                    link.title = title
                    link.brackets = True

            self._ctx.reportProgress("FETCHING", index / len(pending), {})

        return wikicode

    def _fulfill(self, url):
        citation = Citation(url=url)
        citation.freezeOriginal()
        for parser in DefaultChain:
            parser.apply(citation)
        return citation.title

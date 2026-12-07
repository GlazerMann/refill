from mwparserfromhell.nodes.template import Template

from ..models import Citation, Context
from ..utils import Utils
from .formatter import Formatter


class CiteTemplate(Formatter):
    ORDER = [
        "url",
        "archiveurl",
        "deadurl",
        "title",
        "authors",
        "editors",
        "date",
        "year",
        "archivedate",
        "publisher",
        "website",
        "journal",
        "volume",
        "issue",
        "pages",
        "accessdate",
        "via",
        "doi",
        "pmid",
        "pmc",
        "arxiv",
    ]

    """
    Fallback citation templates to use, in case
    MediaWiki:Citoid-template-type-map.json does not
    exist on the wiki.

    Keep a minimal list of common citation templates
    that are almost available on all Wikipedias (we are
    not considering other WMF projects here).
    """
    TEMPLATE_FALLBACK = {
        "webpage": "Cite web",
        "bookSection": "Cite book",
        "book": "Cite book",
        "manuscript": "Cite book",
        "magazineArticle": "Cite news",
        "newspaperArticle": "Cite news",
        "default": "Cite web",
        "journalArticle": "Cite journal",
    }

    def __init__(self, ctx: Context = None):
        super().__init__(ctx)

    def format(self, citation: Citation):
        tname = CiteTemplate.TEMPLATE_FALLBACK.get(
            citation.type, CiteTemplate.TEMPLATE_FALLBACK["default"]
        )
        template = Template(tname)

        for fragment in CiteTemplate.ORDER:
            func = getattr(self, "_fragment_" + fragment, None)
            if func:
                func(template, citation)
            elif fragment in citation:
                template.add(fragment, str(citation[fragment]))

        return str(template)

    def _fragment_date(self, template, citation, field="date", param=None):
        fmt = self._ctx.getDateFormat()
        if field in citation:
            page = self._ctx.getPage()
            lang = "en" if not page else page.site.lang
            template.add(param or field, Utils.formatDate(citation[field], lang, fmt))

    def _fragment_archiveurl(self, template, citation):
        if "archiveurl" in citation:
            template.add("archive-url", citation.archiveurl)

    def _fragment_archivedate(self, template, citation):
        self._fragment_date(
            template, citation, field="archivedate", param="archive-date"
        )

    def _fragment_accessdate(self, template, citation):
        self._fragment_date(template, citation, field="accessdate", param="access-date")

    def _fragment_deadurl(self, template, citation):
        if "archiveurl" in citation and (
            citation.deadurl or citation.isOriginal("deadurl")
        ):
            template.add("url-status", "dead" if citation.deadurl else "live")

    def _fragment_authors(self, template, citation, field="authors"):
        para = "editor" if field == "editors" else "author"
        multiprefix = "editor-" if field == "editors" else ""

        if field not in citation:
            return ""
        elif len(citation[field]) > 1:
            for index, name in enumerate(citation[field]):
                self._generateAuthor(template, name, para, multiprefix, index + 1)
        else:
            self._generateAuthor(template, citation[field][0], para, multiprefix)

    def _fragment_editors(self, template, citation):
        return self._fragment_authors(template, citation, field="editors")

    def _generateAuthor(
        self, template, name, para="author", multiprefix="", index=None
    ):
        istr = str(index) if index else ""

        if isinstance(name, list):
            first, last = (name + ["", ""])[:2]
            if first:
                template.add(multiprefix + "first" + istr, first)
            if last:
                template.add(multiprefix + "last" + istr, last)
        elif name:
            template.add(para + istr, name)

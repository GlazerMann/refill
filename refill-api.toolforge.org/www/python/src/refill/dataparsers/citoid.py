from urllib.parse import quote_plus

from ..models import Citation
from ..utils import session
from .title import is_source_title


class Citoid:
    ENDPOINT = "https://en.wikipedia.org/api/rest_v1/data/citation"
    MAPPING = {
        "default": {
            "url": "url",
            "title": "title",
            "author": "authors",
            "editor": "editors",
            "publisher": "publisher",
            "date": "date",
            "volume": "volume",
            "issue": "issue",
            "pages": "pages",
            "PMID": "pmid",
            "PMCID": "pmc",
            "DOI": "doi",
            "libraryCatalog": "via",
            "websiteTitle": "website",
        },
        "bookSection": {
            "bookTitle": "title",
        },
        "journalArticle": {
            "publicationTitle": "journal",
        },
    }
    UNSUPPORTED_DOMAINS = [
        "jstor.org",
        "www.jstor.org",
    ]

    def apply(self, citation: Citation) -> Citation:
        if "url" not in citation or "parsedUrl" not in citation.raw:
            return citation

        if citation.raw["parsedUrl"].netloc in Citoid.UNSUPPORTED_DOMAINS:
            return citation

        action = Citoid.ENDPOINT + "/mediawiki/" + quote_plus(citation.url)
        response = session.get(action)
        if response.status_code != 200:
            return citation
        try:
            items = response.json()
        except ValueError:
            return citation

        if not isinstance(items, list) or not items or not isinstance(items[0], dict):
            return citation
        data = items[0]
        item_type = data.get("itemType")
        if not isinstance(item_type, str) or not item_type.strip():
            return citation
        if not citation.isOriginal("type"):
            citation.type = item_type

        mapping = {**Citoid.MAPPING["default"], **Citoid.MAPPING.get(item_type, {})}
        for remote, field in mapping.items():
            value = data.get(remote)
            if value is None or citation.isOriginal(field):
                continue
            flat = self._text_for_validation(value)
            if flat is None or any(token in flat for token in ("�", "{{", "}}")):
                continue
            if field == "title" and (
                not is_source_title(value)
                or value.strip() in (citation.url, data.get("url"))
            ):
                continue
            try:
                citation[field] = value
            except ValueError:
                # A malformed field should not discard other usable metadata.
                continue
        return citation

    @staticmethod
    def _text_for_validation(value):
        if isinstance(value, str):
            return value
        if isinstance(value, list):
            components = []
            for name in value:
                if isinstance(name, str):
                    components.append(name)
                elif isinstance(name, list) and all(
                    isinstance(part, str) for part in name
                ):
                    components.extend(name)
                else:
                    return None
            return "".join(components)
        return None

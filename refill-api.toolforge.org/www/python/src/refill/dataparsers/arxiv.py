import re

from ..models import Citation


class ArXiv:
    def __init__(self):
        pass

    def apply(self, citation: Citation) -> Citation:
        if not citation.isOriginal("journal") and citation.journal.startswith("arXiv"):
            # Should not be in |journal=
            del citation.journal

        if "parsedUrl" not in citation.raw:
            return citation

        parsedUrl = citation.raw["parsedUrl"]
        if parsedUrl.netloc not in ["arxiv.org", "www.arxiv.org"]:
            return citation

        if len(parsedUrl.path.segments) < 2 or parsedUrl.path.segments[0] != "abs":
            return citation

        identifier = "/".join(parsedUrl.path.segments[1:]).rstrip("/")
        if not citation.isOriginal("arxiv") and re.fullmatch(
            r"(?:[0-9]{4}\.[0-9]{4,5}|[A-Za-z.-]+/[0-9]{7})(?:v[0-9]+)?",
            identifier,
        ):
            citation.arxiv = identifier

        return citation

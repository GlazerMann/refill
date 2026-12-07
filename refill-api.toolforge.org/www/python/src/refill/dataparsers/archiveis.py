import re
from datetime import datetime
from urllib.parse import urlsplit

from furl import furl

from ..models import Citation


class ArchiveIs:
    supported_domains = {"archive.is", "archive.fo", "archive.li", "archive.today"}

    def apply(self, citation: Citation) -> Citation:
        original = citation.raw.get("parsedUrl")
        soup = citation.raw.get("soup")
        if (
            original is None
            or soup is None
            or original.host not in self.supported_domains
        ):
            return citation

        node = soup.find(id="SHARE_LONGLINK")
        if not node:
            return citation
        try:
            share = urlsplit(node.get("value", ""))
            timestamp, separator, source_url = share.path.lstrip("/").partition("/")
            if share.hostname not in self.supported_domains or not separator:
                return citation
            if re.fullmatch(r"[0-9]{14}", timestamp):
                captured = datetime.strptime(timestamp, "%Y%m%d%H%M%S")
            else:
                captured = datetime.strptime(timestamp, "%Y.%m.%d-%H%M%S")
            if share.query:
                source_url += "?" + share.query
            if share.fragment:
                source_url += "#" + share.fragment
            source = furl(source_url)
            if source.scheme not in {"http", "https"} or not source.host:
                return citation
        except ValueError:
            return citation

        citation.archiveurl = share._replace(
            scheme="https",
            path=f"/{captured.strftime('%Y%m%d%H%M%S')}/{share.path.lstrip('/').split('/', 1)[1]}",
        ).geturl()
        if not citation.isOriginal("archivedate"):
            citation.archivedate = captured.date()
        citation.url = source_url
        citation.raw["parsedUrl"] = source
        citation.raw.pop("soup", None)
        citation.raw.pop("downloaded", None)
        return citation

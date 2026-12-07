import re

from ..models import Citation


class BadAuthors:
    def apply(self, citation: Citation) -> Citation:
        for field in ("authors", "editors"):
            if not citation.isOriginal(field):
                citation[field] = [
                    name for name in citation[field] if self._valid(name)
                ]
        return citation

    @staticmethod
    def _valid(name):
        parts = name if isinstance(name, list) else [name]
        if not parts or any(not isinstance(part, str) for part in parts):
            return False
        return any(part.strip() for part in parts) and not any(
            re.search(r"[|:0-9]", part) for part in parts
        )

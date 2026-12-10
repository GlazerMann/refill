from ..models import Citation
from ..utils.archivepolicy import reject_deprecated_archive


class ArchiveIs:
    """Reject deprecated archive links rather than extracting archive metadata."""

    def apply(self, citation: Citation) -> Citation:
        reject_deprecated_archive(citation.url)
        reject_deprecated_archive(citation.archiveurl)
        return citation

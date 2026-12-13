"""Three read-only provider checks. Availability and response drift are advisory."""

import unittest

from refill.dataparsers import DOI, NCBI, RIS, Citoid, ParseURL
from refill.models import Citation


class LiveTests(unittest.TestCase):
    def test_doi(self):
        citation = Citation(doi="10.1038/nature12373")
        citation.freezeOriginal()
        DOI().apply(citation)
        RIS().apply(citation)
        self.assertTrue(citation.title.strip())

    def test_pubmed(self):
        citation = Citation(pmid="31452104")
        citation.freezeOriginal()
        NCBI().apply(citation)
        RIS().apply(citation)
        self.assertTrue(citation.title.strip())

    def test_citoid(self):
        citation = Citation(url="https://example.org/")
        citation.freezeOriginal()
        ParseURL().apply(citation)
        Citoid().apply(citation)
        self.assertTrue(citation.title.strip())


if __name__ == "__main__":
    unittest.main(verbosity=2)

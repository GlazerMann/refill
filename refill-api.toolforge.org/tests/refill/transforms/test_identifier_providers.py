from unittest.mock import patch

from refill.transforms import FillRef
from refill.utils import Utils
from requests import Response

from ._helpers import ContextTestCase


class TestIdentifierProviders(ContextTestCase):
    def test_identifier_only_reference_uses_doi_or_ncbi_and_ris(self):
        self.context.setPreferences({"addAccessDates": True})
        for identifier, url, kwargs in (
            (
                "doi=10.1234/fixture",
                "https://doi.org/10.1234/fixture",
                {"headers": {"Accept": "application/x-research-info-systems"}},
            ),
            (
                "pmid=123456",
                "https://api.ncbi.nlm.nih.gov/lit/ctxp/v1/pmid",
                {"params": {"format": "ris", "id": "123456", "download": "true"}},
            ),
            (
                "pmc=654321",
                "https://api.ncbi.nlm.nih.gov/lit/ctxp/v1/pmc",
                {"params": {"format": "ris", "id": "654321", "download": "true"}},
            ),
        ):
            with self.subTest(identifier=identifier):
                response = Response()
                response.status_code = 200
                response._content = (
                    b"TY  - JOUR\nTI  - Fixture study\n"
                    b"T2  - Fixture journal\nVL  - 12\nIS  - 3\nER  - \n"
                )
                reference = "{{Cite journal|" + identifier + "}}"
                with patch("refill.utils.session.get", return_value=response) as get:
                    result = self.apply(
                        FillRef(self.context), f"<ref>{reference}</ref>"
                    )
                get.assert_called_once_with(url, **kwargs)
                self.assertIn("RFLc", result)
                self.assertEqual(
                    Utils.unmarkWikicode(result),
                    "<ref>{{Cite journal|title=Fixture study|journal=Fixture journal"
                    f"|volume=12|issue=3|{identifier}" + "}}</ref>",
                )

import unittest
from unittest.mock import patch

import mwparserfromhell
from refill.utils.workload import WorkloadLimitError, check_work_items


class TestFreezeRegression(unittest.TestCase):
    def test_named_uses_and_empty_refs_count_toward_limit(self):
        with patch("refill.utils.workload.MAX_WORK_ITEMS", 2):
            check_work_items(mwparserfromhell.parse('<ref name="a"/><ref></ref>'))
            with self.assertRaises(WorkloadLimitError):
                check_work_items(
                    mwparserfromhell.parse('<ref name="a"/><ref></ref><ref>A</ref>')
                )
class TestCheckWorkItems(unittest.TestCase):
    def test_allows_page_with_more_than_1000_references(self):
        # [[2026 in the United Kingdom]] had 1159 references when the old 1000 cap rejected it.
        wikicode = mwparserfromhell.parse("<ref>A</ref>" * 1159)
        check_work_items(wikicode)

    def test_allows_exactly_2000_references_and_bare_links(self):
        wikicode = mwparserfromhell.parse(
            "<ref>A</ref>" * 1000 + " https://example.org/" * 1000
        )
        check_work_items(wikicode)

    def test_rejects_more_than_2000_references_and_bare_links(self):
        wikicode = mwparserfromhell.parse(
            "<ref>A</ref>" * 1001 + " https://example.org/" * 1000
        )
        with self.assertRaisesRegex(WorkloadLimitError, "more than 2000"):
            check_work_items(wikicode)

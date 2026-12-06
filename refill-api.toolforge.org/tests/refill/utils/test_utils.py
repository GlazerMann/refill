import unittest
from datetime import date

from refill.utils import Utils


class TestUtils(unittest.TestCase):
    def test_protect_and_restore_only_original_markers(self):
        protected = Utils.protectMarkers("old RFLc2LFR", "unique")
        self.assertEqual(Utils.unmarkWikicode(protected + " RFLc3LFR"), protected + " ")
        self.assertEqual(Utils.unprotectMarkers(protected, "unique"), "old RFLc2LFR")

    def test_english_date_formats(self):
        value = date(2001, 2, 3)
        self.assertEqual(Utils.formatDate(value, "en", "mdy"), "February 3, 2001")
        self.assertEqual(Utils.formatDate(value, "en", "dmy"), "3 February 2001")
        self.assertEqual(Utils.formatDate(value, "en", "numeric"), "2001-02-03")

    def test_template_name_whitespace_and_capitalization(self):
        self.assertEqual(Utils.homogenizeTemplateName("  cite web  "), "Cite web")
        self.assertEqual(Utils.homogenizeTemplateName("   "), "")

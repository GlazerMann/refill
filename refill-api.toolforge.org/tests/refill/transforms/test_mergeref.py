import mwparserfromhell
from refill.transforms import MergeRef

from ._helpers import ContextTestCase


class TestMergeRef(ContextTestCase):
    def test_identical_unnamed_references_are_merged(self):
        result = self.apply(
            MergeRef(self.context), "<ref>Same</ref> and <ref>Same</ref>"
        )
        parsed = mwparserfromhell.parse(result)
        refs = parsed.filter_tags()
        self.assertEqual(len(refs), 2)
        self.assertEqual(str(refs[0].get("name").value), "auto")
        self.assertEqual(str(refs[0].contents), "Same")
        self.assertEqual(str(refs[1].get("name").value), "auto")
        self.assertTrue(refs[1].self_closing)

    def test_existing_name_is_reused_and_unique_reference_preserved(self):
        result = self.apply(
            MergeRef(self.context),
            '<ref name="source">Same</ref> <ref>Same</ref> <ref>Different</ref>',
        )
        refs = mwparserfromhell.parse(result).filter_tags()
        self.assertEqual(str(refs[1].get("name").value), "source")
        self.assertTrue(refs[1].self_closing)
        self.assertFalse(refs[2].has("name"))
        self.assertEqual(str(refs[2].contents), "Different")

    def test_different_contents_sharing_name_do_not_remain_conflicting(self):
        result = self.apply(
            MergeRef(self.context),
            '<ref name="x">Short</ref> <ref name="x">Longer</ref>',
        )
        refs = mwparserfromhell.parse(result).filter_tags()
        self.assertEqual(str(refs[0].get("name").value), "x")
        self.assertFalse(refs[1].has("name"))

    def test_generated_name_avoids_existing_names(self):
        result = self.apply(
            MergeRef(self.context),
            '<ref name="auto">Unique</ref> <ref>Same</ref> <ref>Same</ref>',
        )
        refs = mwparserfromhell.parse(result).filter_tags()
        self.assertEqual(str(refs[1].get("name").value), "auto1")
        self.assertEqual(str(refs[2].get("name").value), "auto1")

    def test_self_closing_references_follow_merged_names(self):
        result = self.apply(
            MergeRef(self.context),
            '<ref>A</ref> <ref name="K">A</ref> '
            '<ref name="M"/> <ref name="M">A</ref>',
        )
        refs = mwparserfromhell.parse(result).filter_tags()
        names = {str(ref.get("name").value) for ref in refs}

        self.assertEqual(len(names), 1)
        self.assertEqual(sum(not ref.self_closing for ref in refs), 1)

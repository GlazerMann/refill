from unittest.mock import Mock, patch

from refill.transforms import FillExternal

from ._helpers import ContextTestCase


class TestFillExternal(ContextTestCase):
    def test_adds_title_to_bare_external_link(self):
        transform = FillExternal(self.context)
        parser = Mock()
        parser.apply.side_effect = lambda citation: setattr(
            citation, "title", "Example"
        )
        with patch("refill.transforms.fillexternal.DefaultChain", [parser]):
            result = self.apply(transform, "See https://example.org")
        self.assertEqual(result, "See [https://example.org Example]")
        self.assertEqual(
            self.context.transformMetadata["FillExternal"]["state"], "FETCHING"
        )

    def test_existing_link_title_is_preserved(self):
        transform = FillExternal(self.context)
        parser = Mock()
        with patch("refill.transforms.fillexternal.DefaultChain", [parser]):
            result = self.apply(transform, "See [https://example.org Existing]")
        self.assertEqual(result, "See [https://example.org Existing]")
        parser.apply.assert_not_called()

    def test_parser_exception_propagates(self):
        transform = FillExternal(self.context)
        parser = Mock()
        parser.apply.side_effect = ValueError("download failed")
        with patch("refill.transforms.fillexternal.DefaultChain", [parser]):
            with self.assertRaisesRegex(ValueError, "download failed"):
                self.apply(transform, "https://example.org")

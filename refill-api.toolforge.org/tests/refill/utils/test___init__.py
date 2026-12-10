import unittest

from refill.utils import Parser, Utils, session
from refill.utils.archivepolicy import ArchiveAwareSession
from refill.utils.parser import Parser as ParserImpl
from refill.utils.useragent import USER_AGENT
from refill.utils.utils import Utils as UtilsImpl


class TestUtilsPackage(unittest.TestCase):
    def test_parser_and_utils_are_reexported(self):
        self.assertIs(Parser, ParserImpl)
        self.assertIs(Utils, UtilsImpl)

    def test_session_uses_default_timeout_and_user_agent(self):
        self.assertEqual(session.get.keywords["timeout"], (5, 10))
        self.assertEqual(session.headers["User-Agent"], USER_AGENT)

    def test_session_refuses_deprecated_archives(self):
        self.assertIsInstance(session, ArchiveAwareSession)

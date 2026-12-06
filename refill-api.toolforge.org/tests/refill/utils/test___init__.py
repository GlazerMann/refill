import unittest

from refill.utils import Parser, Utils, session
from refill.utils.http import CONNECT_TIMEOUT, READ_TIMEOUT
from refill.utils.parser import Parser as ParserImpl
from refill.utils.utils import Utils as UtilsImpl


class TestUtilsPackage(unittest.TestCase):
    def test_parser_and_utils_are_reexported(self):
        self.assertIs(Parser, ParserImpl)
        self.assertIs(Utils, UtilsImpl)

    def test_session_uses_default_timeout_and_user_agent(self):
        self.assertEqual((CONNECT_TIMEOUT, READ_TIMEOUT), (5, 10))
        self.assertEqual(
            session.headers["User-Agent"],
            "reFill/2 (https://en.wikipedia.org/wiki/User:Zhaofeng_Li/reFill)",
        )

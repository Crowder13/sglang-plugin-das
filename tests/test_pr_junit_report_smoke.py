import unittest


class PrJunitReportSmokeTests(unittest.TestCase):
    def test_smoke_passes(self):
        self.assertTrue(True)

    def test_smoke_skipped(self):
        self.skipTest("workflow smoke test")

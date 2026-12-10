"""ISSUE-15: an unclosed skip tag must not swallow the page; a 0-word page is not 'read'."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import aio_audit as A  # noqa: E402

BODY = "<h1>Trek costs</h1><p>A licensed trekking guide costs about thirty five dollars per day.</p>"


def parse(html):
    p = A.PageParser()
    p.feed(html)
    return p


class UnclosedSkipTag(unittest.TestCase):
    def test_unclosed_noscript_does_not_swallow_page(self):
        p = parse("<html><head><noscript><img src=x></head><body>" + BODY + "</body></html>")
        self.assertGreater(p.words, 0)
        self.assertEqual(p.blocks[0]["text"], "Trek costs")

    def test_unclosed_nav_does_not_swallow_page(self):
        p = parse("<html><body><div><nav><a>Home</a></div><main>" + BODY + "</main></body></html>")
        self.assertGreater(p.words, 0)

    def test_closed_noscript_still_skipped(self):
        p = parse("<body><noscript><p>Enable JavaScript to see this page now</p></noscript>" + BODY + "</body>")
        self.assertNotIn("JavaScript", " ".join(b["text"] for b in p.blocks))

    def test_zero_word_page_is_not_marked_read(self):
        f = os.path.join(tempfile.mkdtemp(), "e.html")
        open(f, "w", encoding="utf-8").write("<html><body><script>var a=1;</script></body></html>")
        pg = A.load_page("https://z.test/a", {"https://z.test/a": f})
        self.assertTrue(pg["status"].startswith("not read: 0 words"))


if __name__ == "__main__":
    unittest.main()

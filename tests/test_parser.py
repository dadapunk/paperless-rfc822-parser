import tempfile
import unittest
from datetime import datetime
from datetime import timezone
from pathlib import Path

from documents.parsers import ParseError
from paperless.parsers import ParserContext
from paperless_rfc822_parser.parser import RFC822EmailParser

EML = """From: Factura <factura@example.com>
To: yo@example.com
Subject: Factura Bonpreu
Date: Mon, 05 Jan 2026 10:30:00 +0100
MIME-Version: 1.0
Content-Type: text/html; charset=utf-8

<html><body><h1>Factura</h1><p>Total: 12,50 EUR</p></body></html>
"""


class RFC822ParserTests(unittest.TestCase):
    def test_plugin_contract(self):
        self.assertEqual(RFC822EmailParser.supported_mime_types(),
                         {"message/rfc822": ".eml"})
        self.assertEqual(RFC822EmailParser.score("message/rfc822", "a.eml"), 20)
        self.assertIsNone(RFC822EmailParser.score("application/pdf", "a.pdf"))
        for attr in ("name", "version", "author", "url"):
            self.assertTrue(getattr(RFC822EmailParser, attr))

    def test_parse_html_email(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "factura.eml"
            path.write_text(EML, encoding="utf-8")
            with RFC822EmailParser() as parser:
                self.assertFalse(parser.can_produce_archive)
                self.assertFalse(parser.requires_pdf_rendition)
                parser.configure(ParserContext())
                parser.parse(path, "message/rfc822", produce_archive=False)
                text = parser.get_text()
                self.assertIn("Factura Bonpreu", text)
                self.assertIn("Total: 12,50 EUR", text)
                self.assertEqual(
                    parser.get_date().astimezone(timezone.utc),
                    datetime(2026, 1, 5, 9, 30, tzinfo=timezone.utc),
                )
                self.assertIsNone(parser.get_archive_path())
                self.assertIsNone(parser.get_page_count(path, "message/rfc822"))
                thumb = parser.get_thumbnail(path, "message/rfc822")
                self.assertTrue(thumb.exists())
                meta = parser.extract_metadata(path, "message/rfc822")
                keys = {m["key"] for m in meta}
                self.assertIn("subject", keys)
                self.assertIn("from", keys)

    def test_empty_email_raises(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "empty.eml"
            path.write_text("", encoding="utf-8")
            with RFC822EmailParser() as parser:
                with self.assertRaises(ParseError):
                    parser.parse(path, "message/rfc822", produce_archive=False)


if __name__ == "__main__":
    unittest.main()

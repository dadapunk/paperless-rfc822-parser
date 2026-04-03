from __future__ import annotations

import email
import email.policy
from email.utils import parsedate_to_datetime
from pathlib import Path

import html2text
from django.conf import settings
from PIL import Image, ImageDraw, ImageFont

from documents.parsers import DocumentParser
from documents.parsers import ParseError


class RFC822EmailParser(DocumentParser):
    """
    Lightweight RFC822 email parser for Paperless-ngx.
    Uses html2text instead of Tika/Gotenberg for HTML conversion.
    """

    logging_name = "paperless.parsing.rfc822"

    def get_settings(self):
        return None

    def parse(self, document_path: Path, mime_type: str, file_name=None):
        try:
            with open(document_path, "rb") as f:
                msg = email.message_from_binary_file(f, policy=email.policy.default)
        except Exception as e:
            raise ParseError(f"Failed to read email file: {e}") from e

        self.date = self._extract_date(msg)
        self.text = self._extract_text(msg)

        if not self.text or not self.text.strip():
            raise ParseError("No text content could be extracted from the email")

    def _extract_date(self, msg):
        date_str = msg.get("Date")
        if date_str:
            try:
                dt = parsedate_to_datetime(date_str)
                from django.utils.timezone import is_naive, make_aware

                if is_naive(dt):
                    return make_aware(dt)
                return dt
            except (ValueError, TypeError):
                pass
        return None

    def _extract_text(self, msg) -> str:
        parts = []

        subject = msg.get("Subject", "")
        if subject:
            parts.append(f"Subject: {subject}")

        from_addr = msg.get("From", "")
        if from_addr:
            parts.append(f"From: {from_addr}")

        to_addr = msg.get("To", "")
        if to_addr:
            parts.append(f"To: {to_addr}")

        date_str = msg.get("Date", "")
        if date_str:
            parts.append(f"Date: {date_str}")

        parts.append("")

        body_text = self._get_body_text(msg)
        if body_text:
            parts.append(body_text)

        for attachment in msg.iter_attachments():
            filename = attachment.get_filename() or "unnamed"
            content_type = attachment.get_content_type()
            parts.append(f"\n[Attachment: {filename} ({content_type})]")

        return "\n".join(parts)

    def _get_body_text(self, msg) -> str:
        html_content = None
        text_content = None

        if msg.is_multipart():
            for part in msg.walk():
                content_type = part.get_content_type()
                content_disposition = str(part.get("Content-Disposition", ""))

                if "attachment" in content_disposition:
                    continue

                if content_type == "text/plain" and text_content is None:
                    try:
                        text_content = part.get_content()
                    except Exception:
                        pass
                elif content_type == "text/html" and html_content is None:
                    try:
                        html_content = part.get_content()
                    except Exception:
                        pass
        else:
            content_type = msg.get_content_type()
            if content_type == "text/html":
                try:
                    html_content = msg.get_content()
                except Exception:
                    pass
            elif content_type == "text/plain":
                try:
                    text_content = msg.get_content()
                except Exception:
                    pass

        if text_content:
            return str(text_content)

        if html_content:
            h = html2text.HTML2Text()
            h.ignore_links = False
            h.ignore_images = True
            h.body_width = 0
            return h.handle(str(html_content))

        return ""

    def get_thumbnail(
        self, document_path: Path, mime_type: str, file_name=None
    ) -> Path:
        thumb = self.tempdir / "thumb.webp"
        img = Image.new("RGB", (500, 700), color="white")
        draw = ImageDraw.Draw(img)

        try:
            font = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                16,
            )
            font_title = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                20,
            )
        except (OSError, IOError):
            font = ImageFont.load_default()
            font_title = font

        draw.text((20, 20), "Email", fill="#333333", font=font_title)

        try:
            with open(document_path, "rb") as f:
                msg = email.message_from_binary_file(f, policy=email.policy.default)
            subject = msg.get("Subject", "No Subject")
            from_addr = msg.get("From", "Unknown")
            date_str = msg.get("Date", "Unknown")
        except Exception:
            subject = "Unknown"
            from_addr = "Unknown"
            date_str = "Unknown"

        y = 70
        draw.text((20, y), f"From: {from_addr}", fill="#555555", font=font)
        y += 30
        draw.text((20, y), f"Date: {date_str}", fill="#555555", font=font)
        y += 30
        draw.text((20, y), f"Subject: {subject}", fill="#333333", font=font)
        y += 40

        if self.text:
            preview = self.text[:500]
            lines = []
            for line in preview.split("\n"):
                if line.strip():
                    lines.append(line[:70])
                if len(lines) >= 20:
                    break
            for line in lines:
                draw.text((20, y), line, fill="#666666", font=font)
                y += 22

        img.save(thumb, format="WEBP")
        return thumb

    def extract_metadata(self, document_path: Path, mime_type: str):
        result = []
        try:
            with open(document_path, "rb") as f:
                msg = email.message_from_binary_file(f, policy=email.policy.default)

            for header in ["Subject", "From", "To", "Date", "Message-ID"]:
                value = msg.get(header)
                if value:
                    result.append(
                        {
                            "namespace": "",
                            "prefix": "mail",
                            "key": header.lower().replace("-", "_"),
                            "value": str(value),
                        }
                    )
        except Exception:
            pass

        return result

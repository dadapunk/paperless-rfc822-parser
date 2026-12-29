from __future__ import annotations

import datetime
import email
import email.policy
import shutil
import tempfile
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import TYPE_CHECKING
from typing import Self

import html2text
from PIL import Image
from PIL import ImageDraw
from PIL import ImageFont

from documents.parsers import ParseError

if TYPE_CHECKING:
    from types import TracebackType

    from paperless.parsers import MetadataEntry
    from paperless.parsers import ParserContext

_SUPPORTED_MIME_TYPES: dict[str, str] = {
    "message/rfc822": ".eml",
}


class RFC822EmailParser:
    """Lightweight RFC822 email parser for Paperless-ngx 3.x.

    Uses stdlib ``email`` + html2text instead of Tika/Gotenberg for HTML bodies.
    Implements the ``paperless_ngx.parsers`` entry point protocol.
    """

    name: str = "RFC822 Email Parser"
    version: str = "2.0.0"
    author: str = "dadapunk"
    url: str = "https://github.com/dadapunk/paperless-rfc822-parser"

    @classmethod
    def supported_mime_types(cls) -> dict[str, str]:
        return _SUPPORTED_MIME_TYPES

    @classmethod
    def score(
        cls,
        mime_type: str,
        filename: str,
        path: Path | None = None,
    ) -> int | None:
        if mime_type in _SUPPORTED_MIME_TYPES:
            return 20
        return None

    @property
    def can_produce_archive(self) -> bool:
        return False

    @property
    def requires_pdf_rendition(self) -> bool:
        return False

    def __init__(self) -> None:
        self._tempdir = Path(tempfile.mkdtemp(prefix="paperless-rfc822-"))
        self._text: str = ""
        self._date: datetime.datetime | None = None

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        shutil.rmtree(self._tempdir, ignore_errors=True)

    def configure(self, context: ParserContext) -> None:
        pass

    def parse(
        self,
        document_path: Path,
        mime_type: str,
        *,
        produce_archive: bool = True,
    ) -> None:
        try:
            with open(document_path, "rb") as f:
                msg = email.message_from_binary_file(f, policy=email.policy.default)
        except Exception as e:
            raise ParseError(f"Failed to read email file: {e}") from e

        self._date = self._extract_date(msg)
        self._text = self._extract_text(msg)

        if not self._text or not self._text.strip():
            raise ParseError("No text content could be extracted from the email")

    def _extract_date(self, msg) -> datetime.datetime | None:
        date_str = msg.get("Date")
        if date_str:
            try:
                dt = parsedate_to_datetime(date_str)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=datetime.timezone.utc)
                return dt
            except (ValueError, TypeError):
                pass
        return None

    def _extract_text(self, msg) -> str:
        parts = []

        for header in ("Subject", "From", "To", "Date"):
            value = msg.get(header, "")
            if value:
                parts.append(f"{header}: {value}")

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

    def get_text(self) -> str:
        return self._text

    def get_date(self) -> datetime.datetime | None:
        return self._date

    def get_archive_path(self) -> Path | None:
        return None

    def get_thumbnail(
        self,
        document_path: Path,
        mime_type: str,
    ) -> Path:
        thumb = self._tempdir / "thumb.webp"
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
        except OSError:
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

        if self._text:
            preview = self._text[:500]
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

    def get_page_count(
        self,
        document_path: Path,
        mime_type: str,
    ) -> int | None:
        return None

    def extract_metadata(
        self,
        document_path: Path,
        mime_type: str,
    ) -> list[MetadataEntry]:
        result: list[MetadataEntry] = []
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
                        },
                    )
        except Exception:
            pass

        return result

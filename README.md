# paperless-rfc822-parser

Custom parser plugin for [Paperless-ngx](https://github.com/paperless-ngx/paperless-ngx) that adds support for `message/rfc822` (`.eml`) email files.

## Problem

Paperless-ngx rejects `.eml` files with `Unsupported mime type message/rfc822`. This happens when:

- Email IMAP integration saves email body as `.eml` (e.g., Bonpreu/Esclar invoices sent as HTML in the email body, not as PDF attachments)
- `.eml` files are placed in the consume directory

The built-in mail consumer only extracts **attachments** from emails — it cannot process the email body itself as a document.

See related issues (all closed as "not a bug"):
- [#7354](https://github.com/paperless-ngx/paperless-ngx/issues/7354)
- [#5022](https://github.com/paperless-ngx/paperless-ngx/issues/5022)
- [#3044](https://github.com/paperless-ngx/paperless-ngx/issues/3044)
- [#2606](https://github.com/paperless-ngx/paperless-ngx/issues/2606)
- [#2315](https://github.com/paperless-ngx/paperless-ngx/issues/2315)

## Solution

This plugin registers as a third-party parser via Paperless-ngx's entry point plugin system (`paperless_ngx.parsers` group, Paperless-ngx 3.x). No modifications to Paperless-ngx source code are required.

### What it does

1. **Detects** MIME type `message/rfc822`
2. **Extracts** HTML body from the email
3. **Converts** HTML to plain text (using `html2text`)
4. **Generates** a thumbnail
5. **Returns** extracted text for indexing/OCR

### Dependencies

- Python `email` (stdlib) — parse `.eml` files
- [`html2text`](https://github.com/Alir3z4/html2text) — convert HTML to plain text
- [`Pillow`](https://python-pillow.org/) — generate thumbnails (already available in Paperless-ngx)

## Installation

### Option A: pip install (bare metal / vfs)

```bash
# Inside the Paperless-ngx container or virtualenv
pip install paperless-rfc822-parser
```

Then restart Paperless-ngx.

### Option B: Docker / Podman

Add to your Dockerfile or mount the package:

```dockerfile
# In a custom Dockerfile extending paperless-ngx
FROM ghcr.io/paperless-ngx/paperless-ngx:latest
RUN pip install paperless-rfc822-parser
```

Or copy the package and install it:

```bash
podman cp paperless-rfc822-parser/ paperless-ngx:/opt/paperless-rfc822-parser/
podman exec paperless-ngx pip install /opt/paperless-rfc822-parser
podman restart paperless-ngx
```

### Verify installation

Check Paperless-ngx startup logs for:

```
Loaded third-party parser 'RFC822 Email Parser' v2.0.0 by dadapunk (entrypoint: 'rfc822_parser').
```

## Configuration

### Paperless-ngx environment variables

```bash
# Required: enable Tika for email processing pipeline
PAPERLESS_TIKA_ENDPOINT=http://127.0.0.1:9998

# Optional: control email body parsing layout
# 1 = Text, then HTML
# 2 = HTML, then text
# 3 = HTML only
# 4 = Text only (recommended for this parser)
PAPERLESS_EMAIL_PARSE_DEFAULT_LAYOUT=4
```

### Mail rules

In Paperless-ngx UI (`/settings/mail`), create a mail rule for emails without PDF attachments (e.g., Bonpreu invoices):

- **Filter:** `from` contains `bonpreu` or `esclar`
- **Action:** Mark as read / Move to folder
- **Tags:** `factura-compra`

## Architecture

```
paperless_rfc822_parser/
├── __init__.py
└── parser.py          # RFC822EmailParser class
```

### Parser flow

```
.eml file detected (message/rfc822)
    ↓
RFC822EmailParser.parse()
    ↓
email.parser.BytesParser → extract HTML body
    ↓
html2text → convert to plain text
    ↓
get_text() returns extracted content
    ↓
Paperless indexes the document → webhook fires → external bot processes it
```

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Format
ruff check --fix .
```

## Compatibility

- Paperless-ngx v3.x (entry point `paperless_ngx.parsers`)
- Python 3.11+
- v2.0.0 ported to ParserProtocol (v1.x targeted the removed `document_consumer_declaration` hook)
- Tested with Podman on Proxmox LXC (unprivileged, ZFS/vfs storage)

## License

MIT

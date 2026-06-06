"""macOS Apple Mail integration via AppleScript.

Opens a pre-filled compose window in Apple Mail.
The 'from_addr' sets the sender — works if that address is configured
as an account or alias in Apple Mail.
Body is sent as HTML (html content property); falls back to mailto: with
plain text if AppleScript fails.

Design notes:
- HTML body is written to a temp file so it is never embedded inside an
  AppleScript string literal.  AppleScript does not support backslash-escape
  inside double-quoted strings, so any '"' in the body (e.g. style="...")
  would cause a syntax error.
- «class utf8» is avoided because the multi-byte «»  characters are mangled
  when passed through osascript -e.  Instead the file is read with
  `do shell script "cat <path>"` which returns UTF-8 text on macOS.
- Only short, user-supplied strings (subject, addresses) are embedded as
  AppleScript string literals; they go through _esc() which handles '"' and '\\'.
"""
from __future__ import annotations

import logging
import os
import re
import subprocess
import tempfile
import urllib.parse
import webbrowser

logger = logging.getLogger("iam.email.mac")


def send_compose_window(
    to: str, cc: str = "", subject: str = "",
    body: str = "", from_addr: str = "",
) -> None:
    try:
        _open_apple_mail(to, cc, subject, body, from_addr)
    except Exception as e:
        logger.exception("Apple Mail AppleScript error: %s", e)
        _mailto_fallback(to, cc, subject, _strip_html(body))


def _strip_html(html: str) -> str:
    """Strip HTML tags and unescape entities for plain-text fallbacks."""
    import html as html_mod
    text = re.sub(r'<[^>]+>', ' ', html)
    text = re.sub(r' {2,}', ' ', text)
    return html_mod.unescape(text).strip()


def _open_apple_mail(
    to: str, cc: str, subject: str, body: str, from_addr: str,
) -> None:
    # Write HTML to a temp file; AppleScript reads it with `cat` so the
    # HTML content never appears inside an AppleScript string literal.
    fd, html_path = tempfile.mkstemp(suffix=".html", prefix="iam_body_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(body)

        # Only short user-supplied strings need escaping.
        def _esc(s: str) -> str:
            return s.replace("\\", "\\\\").replace('"', '\\"')

        subject_esc = _esc(subject)
        from_esc    = _esc(from_addr)

        # macOS temp paths contain only ASCII alphanumerics, underscores,
        # hyphens, and slashes — safe to embed in an AppleScript string literal.
        # quoted form of "<path>" adds shell single-quoting for the cat call.
        to_recipients = "\n        ".join(
            f'make new to recipient at end of to recipients '
            f'with properties {{address:"{_esc(addr.strip())}"}}'
            for addr in to.split(",") if addr.strip()
        )
        cc_recipients = (
            "\n        ".join(
                f'make new cc recipient at end of cc recipients '
                f'with properties {{address:"{_esc(addr.strip())}"}}'
                for addr in cc.split(",") if addr.strip()
            )
            if cc.strip() else ""
        )
        sender_line = f'set sender to "{from_esc}"' if from_addr.strip() else ""

        script = (
            'tell application "Mail"\n'
            '    activate\n'
            f'    set bodyHtml to do shell script "cat " & quoted form of "{html_path}"\n'
            '    set newMsg to make new outgoing message with properties'
            ' {subject:"' + subject_esc + '", html content:bodyHtml, visible:true}\n'
            '    tell newMsg\n'
            f'        {to_recipients}\n'
            + (f'        {cc_recipients}\n' if cc_recipients else '')
            + (f'        {sender_line}\n' if sender_line else '')
            + '    end tell\n'
            'end tell\n'
        )

        result = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True, text=True, timeout=15,
        )
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or "AppleScript failed")
        logger.info("Apple Mail compose window opened for %s", to)
    finally:
        try:
            os.unlink(html_path)
        except OSError:
            pass


def _mailto_fallback(to: str, cc: str, subject: str, body: str) -> None:
    url = (f"mailto:{urllib.parse.quote(to)}"
           f"?cc={urllib.parse.quote(cc)}"
           f"&subject={urllib.parse.quote(subject)}"
           f"&body={urllib.parse.quote(body)}")
    webbrowser.open(url)

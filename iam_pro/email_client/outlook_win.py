"""Windows Outlook integration via COM automation (pywin32).

Opens a pre-filled compose window in the user's local Outlook client.
The 'from_addr' is set as the sender — useful for group mailboxes that
the user has Send As permission for.  If Outlook is not installed or
win32com is unavailable, falls back to a mailto: link.
Body is sent as HTMLBody so rich-text formatting is preserved.
"""
from __future__ import annotations

import logging
import re
import urllib.parse
import webbrowser


def _strip_html(html: str) -> str:
    import html as html_mod
    text = re.sub(r'<[^>]+>', ' ', html)
    text = re.sub(r' {2,}', ' ', text)
    return html_mod.unescape(text).strip()

logger = logging.getLogger("iam.email.win")


def send_compose_window(
    to: str, cc: str = "", subject: str = "",
    body: str = "", from_addr: str = "",
) -> None:
    try:
        import win32com.client  # type: ignore
        outlook = win32com.client.Dispatch("Outlook.Application")
        mail    = outlook.CreateItem(0)   # 0 = olMailItem

        mail.To       = to
        mail.CC       = cc
        mail.Subject  = subject
        mail.HTMLBody = body

        # Set the "From" account / send-on-behalf address
        if from_addr:
            try:
                # Try to match an Outlook account by SMTP address
                for account in outlook.Session.Accounts:
                    if account.SmtpAddress.lower() == from_addr.lower():
                        mail._oleobj_.Invoke(
                            # PR_SENT_REPRESENTING_NAME / SendUsingAccount
                            0xF000,  # DISPID_SENDITEM_SENDACCOUNT
                            0, 8, 1, account)
                        break
                else:
                    # Fallback: set SentOnBehalfOfName (works for delegates)
                    mail.SentOnBehalfOfName = from_addr
            except Exception as e:
                logger.debug("Could not set From account: %s", e)
                mail.SentOnBehalfOfName = from_addr

        mail.Display(False)   # False = non-modal (user can keep editing)
        logger.info("Outlook compose window opened for %s", to)

    except ImportError:
        logger.warning("pywin32 not available — falling back to mailto:")
        _mailto_fallback(to, cc, subject, _strip_html(body))
    except Exception as e:
        logger.exception("Outlook COM error: %s", e)
        _mailto_fallback(to, cc, subject, _strip_html(body))


def _mailto_fallback(to: str, cc: str, subject: str, body: str) -> None:
    url = (f"mailto:{urllib.parse.quote(to)}"
           f"?cc={urllib.parse.quote(cc)}"
           f"&subject={urllib.parse.quote(subject)}"
           f"&body={urllib.parse.quote(body)}")
    webbrowser.open(url)

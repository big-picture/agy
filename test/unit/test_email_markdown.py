"""The Markdown view is independent of the existing email I/O contract."""

import base64
from dataclasses import asdict
from email.message import EmailMessage
from unittest.mock import Mock

import pytest

from agy.integrations.email import (
    Email,
    GmailEmailAccount,
    GraphEmailAccount,
    ImapSmtpEmailAccount,
    MockEmailAccount,
)

TABLE = (
    "<table><tr><td>Invoice</td><td>MRN</td><td>Truck</td></tr>"
    "<tr><td>9503788173</td><td>26DE945679302506B7</td><td>20ABP943</td></tr></table>"
)
ROW = "| 9503788173 | 26DE945679302506B7 | 20ABP943 |"


@pytest.mark.parametrize("text", ["", "one\r\ntwo", "a < b & **literal** <p>"])
def test_plain_text_is_verbatim(text):
    email = Email(text=text)
    assert email.markdown == text
    with pytest.raises(AttributeError):
        email.markdown = "other"


def test_html_is_converted_without_mutating_the_message():
    email = Email(
        text='<p><a href="https://example.com">Order</a><img src="cid:test"></p>'
        + TABLE,
        body_type="HTML",
    )
    before = asdict(email)
    assert ROW in email.markdown
    assert "Order" in email.markdown
    assert "https://" not in email.markdown and "cid:" not in email.markdown
    assert asdict(email) == before
    email.text = "<strong>new</strong>"
    assert email.markdown == "**new**"


def test_graph_preserves_text_but_separates_adjacent_cells_for_analysis():
    account = GraphEmailAccount(api=Mock(), user_email="me@example.com")
    email = account._graph_message_to_email(
        {"body": {"contentType": "html", "content": TABLE}}
    )
    assert ROW in email.markdown
    assert email.text == "InvoiceMRNTruck950378817326DE945679302506B720ABP943"
    assert email.body_type == "text"
    assert not account.api.mock_calls
    email.text = "updated"
    assert email.markdown == "updated"


@pytest.mark.parametrize("provider", ["mock", "imap"])
@pytest.mark.parametrize("alternative", [True, False])
def test_mime_prefers_html_for_analysis_only(tmp_path, provider, alternative):
    msg = EmailMessage()
    msg.set_content("plain")
    if alternative:
        msg.add_alternative(TABLE, subtype="html")
    msg.add_attachment("<b>unrelated</b>", subtype="html", filename="other.html")
    if provider == "mock":
        email = MockEmailAccount(tmp_path)._eml_to_email(msg, tmp_path / "mail.eml")
    else:
        account = ImapSmtpEmailAccount(
            imap_host="example.com",
            smtp_host="example.com",
            imap_user="me",
            imap_password="fake",
        )
        email = account._imap_message_to_email(msg, "1", "inbox")
    assert email.text == "plain\n"
    if alternative:
        assert ROW in email.markdown
    else:
        assert email.markdown == email.text


def test_gmail_alternative_keeps_existing_plain_body():
    api = Mock()
    api._extract_body.return_value = "plain"
    payload = {
        "mimeType": "multipart/alternative",
        "parts": [
            {"mimeType": "text/plain", "body": {"data": "cGxhaW4="}},
            {
                "mimeType": "text/html",
                "body": {"data": base64.urlsafe_b64encode(TABLE.encode()).decode()},
            },
        ],
    }
    email = GmailEmailAccount(api=api)._gmail_message_to_email({"payload": payload})
    assert ROW in email.markdown
    assert email.text == "plain"

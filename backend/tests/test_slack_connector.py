from urllib.error import HTTPError

import pytest

from app.slack_connector import SlackClient, SlackError, collect_slack


def test_paginated_history_and_evidence():
    calls = []
    def transport(method, params):
        calls.append((method, dict(params)))
        if method == "chat.getPermalink":
            return {"ok": True, "permalink": "https://example.slack.com/archives/C1/p" + params["message_ts"]}
        if "cursor" not in params:
            return {"ok": True, "messages": [{"ts": "1700000002.000001", "user": "U1", "text": "Pilot"}],
                    "response_metadata": {"next_cursor": "next"}}
        return {"ok": True, "messages": [{"ts": "1700000001.000001", "user": "U2", "text": "Proposal"}]}
    result = collect_slack(SlackClient("fake", transport), "T1", "C1", oldest="1700000000")
    assert len(result.records) == 2
    assert not result.rejected
    assert result.records[0].content == "Proposal"
    assert result.records[0].source_uri.startswith("https://example.slack.com/")
    assert calls[2][1]["cursor"] == "next"
    assert calls[2][1]["oldest"] == "1700000000"


def test_rate_limit_retry():
    delays = []
    attempts = []
    def transport(method, params):
        attempts.append(1)
        if len(attempts) == 1:
            raise HTTPError("https://slack.com", 429, "rate limited", {"Retry-After": "2"}, None)
        return {"ok": True, "messages": []}
    assert SlackClient("fake", transport, delays.append).history("C1") == []
    assert delays == [2]


def test_api_error_is_not_empty_history():
    client = SlackClient("fake", lambda *_: {"ok": False, "error": "missing_scope"})
    with pytest.raises(SlackError):
        client.history("C1")


def test_page_limit_rejects_partial_history():
    client = SlackClient("fake", lambda *_: {"ok": True, "messages": [],
                         "response_metadata": {"next_cursor": "next"}})
    with pytest.raises(SlackError, match="page limit"):
        client.history("C1", max_pages=1)


def test_repeated_cursor():
    client = SlackClient("fake", lambda *_: {"ok": True, "messages": [],
                         "response_metadata": {"next_cursor": "next"}})
    with pytest.raises(SlackError, match="repeated"):
        client.history("C1")


def test_missing_token():
    with pytest.raises(ValueError):
        SlackClient("")


def test_missing_cursor_with_more():
    client = SlackClient("fake", lambda *_: {"ok": True, "messages": [], "has_more": True})
    with pytest.raises(SlackError, match="incomplete"):
        client.history("C1")


def test_non_user_message_rejected():
    client = SlackClient("fake", lambda *_: {"ok": True, "messages": [{"ts": "1700000000", "text": "bot"}]})
    result = collect_slack(client, "T1", "C1")
    assert len(result.rejected) == 1
    assert not result.records

"""Bounded, read-only Slack history ingestion with injectable HTTP transport."""
import json
import os
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from .ingestion import ingest
from .schemas import SourceType


class SlackError(RuntimeError):
    pass


class SlackClient:
    def __init__(self, token: str, transport=None, sleep=time.sleep):
        if not token or not token.strip():
            raise ValueError("Slack token required")
        self._token = token
        self._transport = transport or self._http
        self._sleep = sleep

    def _http(self, method, params):
        request = Request("https://slack.com/api/" + method + "?" + urlencode(params),
                          headers={"Authorization": "Bearer " + self._token})
        with urlopen(request, timeout=20) as response:
            return json.load(response)

    def call(self, method, params):
        for attempt in range(4):
            try:
                payload = self._transport(method, params)
            except HTTPError as exc:
                if exc.code == 429 and attempt < 3:
                    try:
                        delay = float(exc.headers.get("Retry-After", "1"))
                    except ValueError:
                        delay = 1
                    if not 0 <= delay <= 60:
                        raise SlackError("rate limit requires later retry") from None
                    self._sleep(delay)
                    continue
                if 500 <= exc.code < 600 and attempt < 3:
                    self._sleep(2 ** attempt)
                    continue
                raise SlackError(f"Slack HTTP error {exc.code}") from None
            except (URLError, TimeoutError):
                if attempt < 3:
                    self._sleep(2 ** attempt)
                    continue
                raise SlackError("Slack network request failed") from None
            except (ValueError, UnicodeError):
                raise SlackError("invalid Slack response") from None
            if not isinstance(payload, dict) or payload.get("ok") is not True:
                raise SlackError("Slack API rejected request; check token and permissions")
            return payload
        raise SlackError("Slack retry limit reached")

    def history(self, channel: str, *, oldest=None, latest=None, max_pages=20):
        if not channel.strip() or not 1 <= max_pages <= 100:
            raise ValueError("channel and bounded page count required")
        params = {"channel": channel, "limit": 15}
        if oldest is not None:
            params["oldest"] = oldest
        if latest is not None:
            params["latest"] = latest
        rows, seen = [], set()
        for _ in range(max_pages):
            page = self.call("conversations.history", params)
            messages = page.get("messages")
            if not isinstance(messages, list):
                raise SlackError("invalid history response")
            for message in messages:
                if not isinstance(message, dict):
                    raise SlackError("invalid message response")
                row = dict(message)
                if isinstance(row.get("ts"), str) and row.get("user") and row.get("text"):
                    link = self.call("chat.getPermalink", {"conversation_id": channel,
                                                          "message_ts": row["ts"]})
                    row["permalink"] = link.get("permalink")
                rows.append(row)
            cursor = (page.get("response_metadata") or {}).get("next_cursor", "")
            if not cursor:
                if page.get("has_more"):
                    raise SlackError("history incomplete: missing pagination cursor")
                return rows
            if not isinstance(cursor, str) or cursor in seen:
                raise SlackError("invalid or repeated pagination cursor")
            seen.add(cursor)
            params["cursor"] = cursor
        raise SlackError("history incomplete: page limit reached")


def collect_slack(client, workspace, channel, **kwargs):
    if not workspace.strip() or not channel.strip():
        raise ValueError("workspace and channel required")
    return ingest(SourceType.SLACK, workspace + "/" + channel,
                  client.history(channel, **kwargs))


def client_from_env():
    return SlackClient(os.environ.get("SLACK_BOT_TOKEN", ""))

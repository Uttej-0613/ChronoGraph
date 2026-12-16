from urllib.error import HTTPError
import pytest

from app.enterprise_connectors import (
    ConnectorError, JsonClient, adf_text, collect_github, collect_jira, github_client, jira_client
)


def pr(number):
    return {"number": number, "created_at": "2023-04-04T11:15:00Z", "user": {"login": "asha"},
            "body": "Pilot only", "title": "Pilot", "html_url": f"https://github.com/demo/repo/pull/{number}"}


def issue():
    return {"key": "PLAT-1", "self": "https://demo.atlassian.net/rest/api/3/issue/1",
            "fields": {"created": "2023-03-21T15:00:00Z", "reporter": {"accountId": "maya"},
                       "summary": "Pilot", "description": {"type": "doc", "content": [
                           {"type": "paragraph", "content": [{"type": "text", "text": "Pilot only"}]}]}}}


def test_github_pagination():
    calls = []
    def transport(path, params):
        calls.append(dict(params))
        return [pr(i) for i in range(1, 101)] if params["page"] == 1 else [pr(101)]
    result = collect_github(github_client("fake", transport=transport), "demo", "repo")
    assert len(result.records) == 101
    assert not result.rejected
    assert calls[1]["page"] == 2


def test_github_page_limit():
    client = github_client("fake", transport=lambda *_: [pr(i) for i in range(1, 101)])
    with pytest.raises(ConnectorError, match="incomplete"):
        collect_github(client, "demo", "repo", 1)


def test_jira_cursor_and_adf():
    calls = []
    def transport(path, params):
        calls.append(dict(params))
        return {"issues": [issue()], "isLast": False, "nextPageToken": "next"} if len(calls) == 1 else {"issues": [], "isLast": True}
    result = collect_jira(jira_client("https://demo.atlassian.net", "a@example.com", "fake", transport=transport), "project = PLAT")
    assert result.records[0].content == "Pilot only"
    assert calls[1]["nextPageToken"] == "next"


def test_jira_missing_cursor():
    client = jira_client("https://demo.atlassian.net", "a@example.com", "fake", transport=lambda *_: {"issues": [], "isLast": False})
    with pytest.raises(ConnectorError, match="cursor"):
        collect_jira(client, "project = PLAT")


def test_retry():
    calls, delays = [], []
    def transport(*_):
        calls.append(1)
        if len(calls) == 1:
            raise HTTPError("https://api.github.com", 429, "limited", {"Retry-After": "2"}, None)
        return []
    assert not collect_github(github_client("fake", transport=transport, sleep=delays.append), "demo", "repo").records
    assert delays == [2]


def test_auth_error():
    def transport(*_):
        raise HTTPError("https://api.github.com", 401, "unauthorized", {}, None)
    with pytest.raises(ConnectorError, match="401"):
        collect_github(github_client("fake", transport=transport), "demo", "repo")


def test_origin_validation():
    with pytest.raises(ValueError):
        JsonClient("http://example.com", "secret")


def test_adf_paragraphs():
    assert adf_text({"type": "doc", "content": [{"type": "text", "text": "a"}, {"type": "text", "text": "b"}]}) == "a\nb"

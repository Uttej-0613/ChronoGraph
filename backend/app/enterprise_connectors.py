"""Read-only GitHub and Jira collection, with bounded pagination."""
import base64
import json
import time
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError

from .ingestion import ingest
from .schemas import SourceType


class ConnectorError(RuntimeError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class JsonClient:
    def __init__(self, origin, authorization, transport=None, sleep=time.sleep):
        parsed = urlsplit(origin)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.path not in ("", "/") or parsed.query or parsed.fragment:
            raise ValueError("HTTPS origin required")
        self.origin = origin.rstrip("/")
        self.authorization = authorization
        self.transport = transport or self._http
        self.sleep = sleep

    def _http(self, path, params):
        req = Request(self.origin + path + "?" + urlencode(params),
                      headers={"Authorization": self.authorization, "Accept": "application/json"})
        with build_opener(NoRedirect()).open(req, timeout=20) as response:
            return json.load(response)

    def get(self, path, params):
        for attempt in range(4):
            try:
                return self.transport(path, params)
            except HTTPError as exc:
                if attempt < 3 and (exc.code == 429 or 500 <= exc.code < 600):
                    try:
                        delay = float(exc.headers.get("Retry-After", str(2 ** attempt)))
                    except (ValueError, AttributeError):
                        delay = 2 ** attempt
                    if not 0 <= delay <= 60:
                        raise ConnectorError("retry later") from None
                    self.sleep(delay)
                    continue
                raise ConnectorError(f"HTTP {exc.code}") from None
            except (URLError, TimeoutError):
                if attempt == 3:
                    raise ConnectorError("network failure") from None
                self.sleep(2 ** attempt)
            except ValueError:
                raise ConnectorError("invalid JSON response") from None
        raise ConnectorError("retry limit")


def github_client(token, **kwargs):
    if not token.strip():
        raise ValueError("GitHub token required")
    return JsonClient("https://api.github.com", "Bearer " + token, **kwargs)


def jira_client(origin, email, token, **kwargs):
    if not email.strip() or not token.strip():
        raise ValueError("Jira credentials required")
    auth = base64.b64encode(f"{email}:{token}".encode()).decode()
    return JsonClient(origin, "Basic " + auth, **kwargs)


def collect_github(client, owner, repo, max_pages=20):
    if not owner.strip() or not repo.strip() or not 1 <= max_pages <= 100:
        raise ValueError("repository and bounded page count required")
    path = f"/repos/{quote(owner, safe='')}/{quote(repo, safe='')}/pulls"
    rows = []
    for page in range(1, max_pages + 1):
        batch = client.get(path, {"state": "all", "per_page": 100, "page": page, "sort": "created", "direction": "asc"})
        if not isinstance(batch, list) or len(batch) > 100:
            raise ConnectorError("invalid GitHub page")
        rows.extend(batch)
        if len(batch) < 100:
            return ingest(SourceType.GITHUB, owner.lower() + "/" + repo.lower(), rows)
    raise ConnectorError("GitHub history incomplete: page limit reached")


def adf_text(value):
    """Extract text from Jira's Atlassian Document Format without executing markup."""
    if isinstance(value, str):
        return value
    if not isinstance(value, dict):
        return ""
    if value.get("type") == "text":
        return value.get("text", "") if isinstance(value.get("text"), str) else ""
    children = value.get("content", [])
    if not isinstance(children, list):
        return ""
    separator = "\n" if value.get("type") in ("doc", "bulletList", "orderedList", "listItem") else ""
    return separator.join(adf_text(child) for child in children)


def collect_jira(client, jql, max_pages=20):
    if not jql.strip() or not 1 <= max_pages <= 100:
        raise ValueError("JQL and bounded page count required")
    params = {"jql": jql, "maxResults": 50, "fields": "created,reporter,description,summary"}
    rows, seen = [], set()
    for _ in range(max_pages):
        page = client.get("/rest/api/3/search/jql", params)
        if not isinstance(page, dict) or not isinstance(page.get("issues"), list):
            raise ConnectorError("invalid Jira page")
        for issue in page["issues"]:
            if isinstance(issue, dict) and isinstance(issue.get("fields"), dict):
                issue = dict(issue, fields=dict(issue["fields"]))
                issue["fields"]["description"] = adf_text(issue["fields"].get("description"))
            rows.append(issue)
        cursor = page.get("nextPageToken")
        if page.get("isLast") is True:
            return ingest(SourceType.JIRA, client.origin, rows)
        if not isinstance(cursor, str) or not cursor or cursor in seen:
            raise ConnectorError("Jira history incomplete: invalid cursor")
        seen.add(cursor)
        params["nextPageToken"] = cursor
    raise ConnectorError("Jira history incomplete: page limit reached")

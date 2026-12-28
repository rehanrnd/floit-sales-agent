"""Gmail lewat HTTPS (port 443), untuk VPS yang memblokir SMTP/IMAP keluar.
Hanya stdlib. Kredensial dari env: GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN."""
import base64
import json
import time
import urllib.parse
import urllib.request

from .config import env

API = "https://gmail.googleapis.com/gmail/v1/users/me"
_tok = {"v": None, "exp": 0}


def configured():
    return all(env(k) for k in ("GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET", "GMAIL_REFRESH_TOKEN"))


def _access_token():
    if _tok["v"] and time.time() < _tok["exp"] - 60:
        return _tok["v"]
    data = urllib.parse.urlencode({
        "client_id": env("GMAIL_CLIENT_ID"), "client_secret": env("GMAIL_CLIENT_SECRET"),
        "refresh_token": env("GMAIL_REFRESH_TOKEN"), "grant_type": "refresh_token"}).encode()
    with urllib.request.urlopen(urllib.request.Request("https://oauth2.googleapis.com/token", data=data), timeout=30) as r:
        j = json.load(r)
    _tok["v"], _tok["exp"] = j["access_token"], time.time() + int(j.get("expires_in", 3600))
    return _tok["v"]


def _call(method, path, body=None):
    req = urllib.request.Request(API + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {_access_token()}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
    return json.loads(raw) if raw else {}


def profile():
    return _call("GET", "/profile")


LABEL = "sales-agent"
_label = {"id": None}


def label_id():
    if _label["id"]:
        return _label["id"]
    for lb in _call("GET", "/labels").get("labels", []):
        if lb["name"] == LABEL:
            _label["id"] = lb["id"]; return lb["id"]
    _label["id"] = _call("POST", "/labels", {"name": LABEL, "labelListVisibility": "labelShow",
                                              "messageListVisibility": "show"})["id"]
    return _label["id"]


def send_raw(rfc822_bytes):
    """Kirim, lalu beri label 'sales-agent' pada pesan terkirim supaya balasan di thread itu bisa dikenali."""
    raw = base64.urlsafe_b64encode(rfc822_bytes).decode()
    sent = _call("POST", "/messages/send", {"raw": raw})
    try:
        _call("POST", f"/messages/{sent['id']}/modify", {"addLabelIds": [label_id()]})
    except Exception:  # noqa: BLE001 - label gagal tidak boleh menggagalkan pengiriman
        pass
    return sent


def labeled_thread_ids(days=30, max_results=100):
    q = urllib.parse.urlencode({"q": f"label:{LABEL} newer_than:{days}d", "maxResults": max_results})
    return [t["id"] for t in _call("GET", f"/threads?{q}").get("threads", [])]


def thread_messages(thread_id):
    """Pesan dalam thread: id, From, Message-ID (metadata saja)."""
    q = "format=metadata&metadataHeaders=From&metadataHeaders=Message-ID"
    out = []
    for m in _call("GET", f"/threads/{thread_id}?{q}").get("messages", []):
        h = {x["name"].lower(): x["value"] for x in m["payload"]["headers"]}
        out.append({"id": m["id"], "from": h.get("from", ""), "message_id": h.get("message-id", ""),
                    "labels": m.get("labelIds", [])})
    return out


def search_ids(q, max_results=50):
    qs = urllib.parse.urlencode({"q": q, "maxResults": max_results})
    return [m["id"] for m in _call("GET", f"/messages?{qs}").get("messages", [])]


def list_unread(max_results=50):
    q = urllib.parse.urlencode({"q": "is:unread in:inbox", "maxResults": max_results})
    return [m["id"] for m in _call("GET", f"/messages?{q}").get("messages", [])]


def get_raw(msg_id):
    j = _call("GET", f"/messages/{msg_id}?format=raw")
    return base64.urlsafe_b64decode(j["raw"] + "=" * (-len(j["raw"]) % 4))


def mark_read(msg_id):
    _call("POST", f"/messages/{msg_id}/modify", {"removeLabelIds": ["UNREAD"]})

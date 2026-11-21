"""Push a generated page jar into a running vividime BI server over its own RPC.

The upload path is the one the product's own desktop client (``g5.api.client.proc.
ImportProc``) and the H5 management console use::

    POST /bi/?proc=9&req=818&action=importJar&isAjax=true&fromClient=true
              &_htmlstream_=true&_fireTS_=..&pageId=..
         multipart: jfile=<jar>, type=<file name>
      -> {"jarCachePath": "<server side cache path>"}

    POST /bi/?proc=9&req=818&action=importAsset&isAjax=true&_rIdx_=-1
              &fromClient=true&_htmlstream_=true&jarCachePath=..&overwrite=false
      -> empty body on success (the server writes the audit log line "资源导入成功")

The session is a plain BI session; we create it with the server's own login RPC::

    GET /bi/?proc=1&au_act=login&adminv=<user>&passv=<password>&isAjax=true

Note: on a *desktop* edition the deploy proc additionally requires the server to
have a desktop login (the Electron shell creates it).  When that login is absent
the server answers with the login page instead of JSON; the function reports that
as ``desktop_login_required``.
"""
from __future__ import annotations

import http.cookiejar
import json
import mimetypes
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zlib

USER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X) vdbi/1.0"


class ImportError_(Exception):
    def __init__(self, code, detail):
        super().__init__("%s: %s" % (code, detail))
        self.code = code
        self.detail = detail


def _opener():
    jar = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    op.addheaders = [("User-Agent", USER_AGENT)]
    return op, jar


def _bihome_page(op, base):
    """Prime the session cookie by loading the application root."""
    req = urllib.request.Request(base + "/bi/")
    with op.open(req, timeout=30) as resp:
        return resp.status


def _login(op, base, user, password):
    qs = urllib.parse.urlencode({"proc": 1, "au_act": "login", "adminv": user,
                                 "passv": password, "isAjax": True})
    with op.open(base + "/bi/?" + qs, timeout=30) as resp:
        body = resp.read()
    if not body:
        raise ImportError_("login_failed", "empty login response")
    try:
        raw = zlib.decompress(body) if body[:1] == b"x" else body
    except zlib.error:
        raise ImportError_("login_failed", body[:200].decode("utf-8", "replace"))
    if b"loginSucc" not in raw:
        raise ImportError_("login_failed", raw[:200].decode("utf-8", "replace"))
    # the payload is short(3) + entries; "loginSucc" is a boolean entry written as
    # FF FB <value> <len> "loginSucc", so the flag sits immediately before the key
    idx = raw.find(b"\x00\x09loginSucc")
    ok = idx >= 1 and raw[idx - 1:idx] == b"\x01"
    return ok, raw


def _multipart(fields, files):
    boundary = "----vdbi" + uuid.uuid4().hex
    out = []
    for name, value in fields.items():
        out.append(("--%s\r\n" % boundary).encode())
        out.append(('Content-Disposition: form-data; name="%s"\r\n\r\n' % name).encode())
        out.append(str(value).encode("utf-8") + b"\r\n")
    for name, (filename, data) in files.items():
        ctype = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        out.append(("--%s\r\n" % boundary).encode())
        out.append(('Content-Disposition: form-data; name="%s"; filename="%s"\r\n'
                    % (name, filename)).encode("utf-8"))
        out.append(("Content-Type: %s\r\n\r\n" % ctype).encode())
        out.append(data + b"\r\n")
    out.append(("--%s--\r\n" % boundary).encode())
    return b"".join(out), "multipart/form-data; boundary=" + boundary


def _is_login_page(body):
    return b"desktopLoginRoot" in body or body[1:15] == b"!doctype html" or b"<html" in body[:40]


def import_jar(jar_path, server="http://127.0.0.1:8090", user="admin", password="g5",
               overwrite=False, timeout=120, desktop_account=None, desktop_password=None,
               new_path=None):
    """Upload ``jar_path`` and import it.  Returns a dict describing each step."""
    base = server.rstrip("/")
    if base.endswith("/bi"):
        base = base[:-3]
    op, _jar = _opener()
    result = {"server": base, "jar": os.path.abspath(jar_path), "steps": {}}

    _bihome_page(op, base)
    ok, _raw = _login(op, base, user, password)
    result["steps"]["login"] = {"ok": ok, "user": user}
    if not ok:
        raise ImportError_("login_failed", "loginSucc was false")

    with open(jar_path, "rb") as fh:
        data = fh.read()
    filename = os.path.basename(jar_path)
    ts = int(time.time() * 1000)
    page_id = ts * 1000 + 17
    qs = urllib.parse.urlencode({"proc": 9, "req": 818, "action": "importJar",
                                 "isAjax": "true", "rIdx_": -1, "fromClient": "true",
                                 "_htmlstream_": "true", "_fireTS_": ts, "pageId": page_id})
    body, ctype = _multipart({"type": filename}, {"jfile": (filename, data)})
    def _upload():
        req = urllib.request.Request(base + "/bi/?" + qs, data=body, method="POST",
                                     headers={"Content-Type": ctype,
                                              "Content-Length": str(len(body))})
        try:
            with op.open(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:  # pragma: no cover
            return exc.read()

    up = _upload()
    if _is_login_page(up) and desktop_account and desktop_password:
        dl = desktop_login(desktop_account, desktop_password, base, opener=op)
        result["steps"]["desktopLogin"] = dl
        if dl["ok"]:
            up = _upload()
    if _is_login_page(up) or not up.startswith(b"{"):
        raise ImportError_("desktop_login_required",
                           "the deploy proc answered with the login page; on a desktop edition "
                           "open the desktop client (it performs the desktop login) and retry, "
                           "or import the jar from the web console")
    info = json.loads(up.decode("utf-8"))
    cache_path = info.get("jarCachePath")
    result["steps"]["upload"] = {"ok": bool(cache_path), "jarCachePath": cache_path}
    if not cache_path:
        raise ImportError_("upload_failed", up[:400].decode("utf-8", "replace"))

    ts = int(time.time() * 1000)
    qs = urllib.parse.urlencode({"proc": 9, "req": 818, "action": "importAsset",
                                 "isAjax": "true", "_rIdx_": -1, "fromClient": "true",
                                 "_htmlstream_": "true", "jarCachePath": cache_path,
                                 "overwrite": "true" if overwrite else "false",
                                 "_fireTS_": ts,
                                 **({"newPath": new_path} if new_path else {})})
    req = urllib.request.Request(base + "/bi/?" + qs, data=b"", method="POST",
                                 headers={"Content-Length": "0"})
    try:
        with op.open(req, timeout=timeout) as resp:
            resp_body = resp.read()
            status = resp.status
    except urllib.error.HTTPError as exc:  # pragma: no cover
        resp_body, status = exc.read(), exc.code
    if _is_login_page(resp_body):
        raise ImportError_("desktop_login_required", "importAsset answered with the login page")
    result["steps"]["import"] = {"ok": status == 200, "http": status,
                                 "body": resp_body.decode("utf-8", "replace")[:400]}
    return result


def desktop_login(account, password, server="http://127.0.0.1:8090", opener=None):
    """Perform the desktop (club) login that the Electron shell normally does.

    The server keeps the resulting ``DesktopUserModel`` in memory; while it is
    present ``proc=9`` accepts deploys (import).  Without it the same requests
    are answered with the login page.

    The body is the same wire format as a page file: ``short(709)`` + InfoData
    entries, zlib compressed (``InfoData`` idx is 709, as the H5 client sets).
    """
    from . import g5io as G

    base = server.rstrip("/")
    if base.endswith("/bi"):
        base = base[:-3]
    own = opener is None
    if own:
        op, _ = _opener()
        _bihome_page(op, base)
    else:
        op = opener
    body = zlib.compress(G.serialize(G.INFO(709, [
        ("loginAccount", G.S(account)),
        ("loginPassword", G.S(password)),
        ("autoLogin", G.B(True)),
    ])), 6)
    qs = urllib.parse.urlencode({"proc": 9, "action": "loginWithPwd", "req": 860,
                                 "isAjax": "true", "_fireTS_": int(time.time() * 1000),
                                 "_rIdx_": 0})
    req = urllib.request.Request(base + "/bi/?" + qs, data=body, method="POST",
                                 headers={"Content-Type": "application/octet-stream"})
    with op.open(req, timeout=60) as resp:
        raw = resp.read()
    payload = zlib.decompress(raw) if raw[:1] == b"x" else raw
    # payload = short(3) + array(1) of InformIns; the Ins fields follow its index
    r = G.Reader(payload[2:])
    node = G.parse_value(r, r.i2(), 2)
    ins = node[1][0] if node[0] == "arr" and node[1] else node
    msg = G.get(ins, "message")
    lvl = G.get(ins, "level")
    message = msg[1] if msg else ""
    level = lvl[1] if lvl else 0
    return {"ok": level == 1 and not message, "level": level, "message": message}

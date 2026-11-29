#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
三國志 Lite — 文字橋接器（零依賴，Python 標準庫）

Agent 不需要任何瀏覽器工具：只用 HTTP 讀純文字、回純文字。
遊戲頁面（你觀戰的那個瀏覽器分頁）每秒向橋取令、執行、回報結果；
橋本身不含遊戲邏輯，只負責排隊與轉交。

啟動：
    python3 examples/bridge.py            # 監聽 127.0.0.1:8753

然後在遊戲頁面的主控台（F12）執行：
    SGS.bridge('http://127.0.0.1:8753')

Agent 端（curl 範例）：
    curl 'http://127.0.0.1:8753/state?f=0'                 # 純文字局勢（魏視角）
    curl 'http://127.0.0.1:8753/actions?f=0'               # 合法動作 JSON
    curl -X POST 'http://127.0.0.1:8753/act?f=0' \
         -H 'Content-Type: application/json' \
         -d '{"type":"cmd","officer":0,"cmd":"farm"}'    # 下令，回結果＋新局勢文字
    curl -X POST 'http://127.0.0.1:8753/cmd' \
         -H 'Content-Type: application/json' \
         -d '{"cmd":"advance"}'                          # 進入下一月（立即結算；頁面開了逐月確認才需等待確認）
    curl -X POST 'http://127.0.0.1:8753/cmd' \
         -H 'Content-Type: application/json' \
         -d '{"cmd":"claim","f":2}'                      # 把吳認領給 Agent
"""
import json
import os
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

HOST, PORT = "127.0.0.1", 8753
_lock = threading.Lock()
_cond = threading.Condition()
_pending = []          # 待頁面取走的指令
_waiters = {}          # id -> (Event, holder dict)
_next_id = [1]
_last_poll = [0.0]
_poll_waiting = [0]    # 正在長輪詢等待的頁面請求數
_tokens = {}           # 勢力 -> 認領 token（經橋 claim 時發放，release 時註銷）

_NOTES_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sg_notes.json")


def _load_notes():
    try:
        with open(_NOTES_PATH, encoding="utf-8") as fh:
            return {int(k): v for k, v in json.load(fh).items()}
    except Exception:
        return {}


def _save_notes():
    try:
        with open(_NOTES_PATH, "w", encoding="utf-8") as fh:
            json.dump(_notes, fh, ensure_ascii=False, indent=1)
    except Exception:
        pass


_notes = _load_notes()  # 勢力 -> [{ts, text}]，存橋端，跨局保留


def _check_token(f, provided):
    """勢力未經橋認領時開放；已認領則必須出示 token。"""
    tok = _tokens.get(int(f))
    return tok is None or (provided is not None and secrets.compare_digest(str(provided), tok))

HELP = __doc__


def enqueue(cmd):
    with _cond:
        cid = _next_id[0]
        _next_id[0] += 1
        cmd = dict(cmd, id=cid)
        ev = threading.Event()
        holder = {}
        _waiters[cid] = (ev, holder)
        _pending.append(cmd)
        _cond.notify_all()
    return cid, ev, holder


def call_page(cmd, timeout=120):
    """把指令交給遊戲頁面並等結果。回 (status, payload)。"""
    if _poll_waiting[0] == 0 and time.time() - _last_poll[0] > 6:
        return 503, {"ok": False, "error": "遊戲頁面未連接：請在遊戲頁面主控台執行 SGS.bridge('http://127.0.0.1:8753')"}
    cid, ev, holder = enqueue(cmd)
    if not ev.wait(timeout):
        with _lock:
            _waiters.pop(cid, None)
        return 504, {"ok": False, "error": "遊戲頁面逾時未回應"}
    return 200, holder.get("result", {"ok": False, "error": "空結果"})


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        data = body.encode("utf-8") if isinstance(body, str) else json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.end_headers()

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path == "/":
            return self._send(200, HELP, "text/plain")
        if u.path == "/poll":  # 遊戲頁面長輪詢取令：有令即返，無令最多等 25 秒
            _last_poll[0] = time.time()
            _poll_waiting[0] += 1
            try:
                with _cond:
                    if not _pending:
                        _cond.wait(timeout=25)
                    cmds = _pending[:]
                    _pending.clear()
            finally:
                _poll_waiting[0] -= 1
                _last_poll[0] = time.time()
            return self._send(200, cmds)
        if u.path == "/state":
            f = int(q.get("f", ["1"])[0])
            code, res = call_page({"cmd": "state", "f": f})
            if code != 200:
                return self._send(code, res)
            if q.get("format", ["text"])[0] == "json":
                return self._send(200, res.get("json", {}))
            return self._send(200, res.get("text", ""), "text/plain")
        if u.path == "/actions":
            f = int(q.get("f", ["1"])[0])
            code, res = call_page({"cmd": "actions", "f": f})
            return self._send(code, res)
        if u.path == "/notes":
            f = int(q.get("f", ["0"])[0])
            return self._send(200, {"ok": True, "f": f, "notes": _notes.get(f, [])})
        return self._send(404, {"ok": False, "error": "unknown path"})

    def do_POST(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n) if n else b"{}"
        try:
            body = json.loads(raw.decode("utf-8") or "{}")
        except Exception:
            return self._send(400, {"ok": False, "error": "請求本文不是 JSON"})
        if u.path == "/result":  # 遊戲頁面回報結果
            with _cond:
                w = _waiters.pop(body.get("id"), None)
            if w:
                ev, holder = w
                holder["result"] = body.get("result")
                ev.set()
            return self._send(200, {"ok": True})
        if u.path == "/notes":
            f = int(body.get("f", 0))
            if not _check_token(f, body.get("token") or self.headers.get("X-Agent-Token")):
                return self._send(403, {"ok": False, "error": "token 不符：此勢力已由其他 Agent 認領"})
            text = str(body.get("text", "")).strip()
            if not text:
                return self._send(400, {"ok": False, "error": "text 不可為空"})
            _notes.setdefault(f, []).append({"ts": time.strftime("%Y-%m-%d %H:%M"), "text": text[:1000]})
            _save_notes()
            return self._send(200, {"ok": True, "f": f, "count": len(_notes[f])})
        if u.path == "/cmd":
            cmd = body.get("cmd")
            if cmd in ("act", "mail", "ready") and "f" in body:
                if not _check_token(body["f"], body.get("token") or self.headers.get("X-Agent-Token")):
                    return self._send(403, {"ok": False, "error": "token 不符：此勢力已由其他 Agent 認領"})
            code, res = call_page(body)
            if cmd == "claim" and code == 200 and isinstance(res, dict) and res.get("ok"):
                tok = secrets.token_hex(4)
                _tokens[int(body.get("f"))] = tok
                res = dict(res, token=tok)
            if cmd == "release":
                _tokens.pop(int(body.get("f", -1)), None)
            return self._send(code, res)
        if u.path == "/act":
            f = int(q.get("f", ["1"])[0])
            if not _check_token(f, body.get("token") or self.headers.get("X-Agent-Token") or q.get("token", [None])[0]):
                return self._send(403, {"ok": False, "error": "token 不符：此勢力已由其他 Agent 認領"})
            code, res = call_page({"cmd": "act", "f": f, "action": body})
            return self._send(code, res)
        if u.path == "/advance":
            code, res = call_page({"cmd": "advance"})
            return self._send(code, res)
        return self._send(404, {"ok": False, "error": "unknown path"})


if __name__ == "__main__":
    print(f"文字橋已啟動：http://{HOST}:{PORT}（GET / 看說明）")
    ThreadingHTTPServer((HOST, PORT), H).serve_forever()

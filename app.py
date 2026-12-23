"""Loopback-only Flask demo. Run python app.py --practice for a key-free demo."""
import argparse
import json
import re
from time import perf_counter
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import logging
import os
from pathlib import Path
import subprocess
import webbrowser
from secrets import token_hex
from threading import Lock

from flask import Flask, jsonify, render_template, request, session
from werkzeug.serving import make_server

from providers import Gemini, Practice, config
from reception import Reception, EMERGENCY, URGENT, plain

def create_app(provider, use_n8n=False, webhook_port=5678):
    app = Flask(__name__, static_folder=None)
    app.config.update(SECRET_KEY=token_hex(32), SESSION_COOKIE_SAMESITE="Strict",
                      MAX_CONTENT_LENGTH=4096, TRUSTED_HOSTS=["localhost", "127.0.0.1"])
    # Docker Desktop forwards n8n requests with this Host header. Keep the
    # development server bound to loopback even when n8n runs in a container.
    if use_n8n:
        app.config["TRUSTED_HOSTS"].append("host.docker.internal")
    desk = Reception(provider)
    drafts = {}
    guard = Lock()
    label = ("n8n + " if use_n8n else "") + provider.mode

    def through_n8n(text, caller, timeout):
        # Never hold the session lock while the workflow calls /api/turn.
        start = perf_counter()
        payload = json.dumps({"text": text, "sessionId": caller}).encode()
        webhook = Request(f"http://127.0.0.1:{webhook_port}/webhook/willow-lane-turn",
                          data=payload, headers={"Content-Type": "application/json"})
        with urlopen(webhook, timeout=timeout) as stream:
            result = json.load(stream)
        if (not isinstance(result, dict) or not isinstance(result.get("reply"), str)
                or not isinstance(result.get("free"), dict) or not result.get("source")):
            raise ValueError("No turn returned")
        result["ms"] = round((perf_counter() - start)*1000, 2)
        return result

    @app.post("/api/connect")
    def connect():
        # A separate greeting cannot affect a draft, even if the caller has
        # an appointment waiting for confirmation in another tab.
        if not use_n8n or not request.is_json:
            return jsonify(error="Use the n8n launcher to connect."), 400
        try:
            result = through_n8n("Hello", "welcome-" + token_hex(12), 8)
            if result["source"] != "welcome" or "output" not in result:
                return jsonify(error="Check the Python URL in the n8n HTTP Request node."), 502
            return jsonify(reply=result["reply"], ms=result["ms"], free=result["free"])
        except HTTPError as error:
            if error.code == 404:
                return jsonify(error="Publish Willow Lane in n8n once, then click Retry."), 503
        except (URLError, TimeoutError):
            return jsonify(error="Start your local n8n service, then click Retry."), 503
        except (ValueError, OSError):
            pass
        return jsonify(error="Check the Willow Lane workflow in n8n and click Retry."), 502

    @app.after_request
    def private(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.get("/")
    def home():
        with guard:
            drafts.pop(session.get("caller"), None)
            session["caller"] = token_hex(16)
        return render_template("index.html", mode=label, free=desk.free())

    @app.post("/api/chat")
    @app.post("/api/turn")
    def chat():
        data = request.get_json(silent=True)
        text = data.get("text") if isinstance(data, dict) else None
        if not isinstance(text, str) or not text.strip() or len(text) > 300:
            return jsonify(error="Enter 1 to 300 characters."), 400
        if request.path == "/api/turn":
            # Only the n8n workflow uses this route. No browser cookie is required.
            caller = data.get("sessionId", "")
            if not isinstance(caller, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", caller):
                return jsonify(error="Invalid session"), 400
        else:
            caller = session.setdefault("caller", token_hex(16))
            if use_n8n:
                start = perf_counter()
                try:
                    return jsonify(through_n8n(text, caller, 42))
                except Exception:
                    emergency = bool(EMERGENCY.search(plain(text)))
                    with guard:
                        drafts.pop(caller, None)
                    message = "I can't verify booking status. Check that the local n8n workflow is published."
                    return jsonify(reply=URGENT if emergency else message, mode=label, score=None,
                                   source="emergency" if emergency else "workflow-offline",
                                   draft=None, pending=False, free=desk.free(),
                                   ms=round((perf_counter() - start)*1000, 2))
        # The demo serialises turns, including two submits in the same browser.
        with guard:
            response, draft = desk.respond(text.strip(), drafts.get(caller))
            if draft:
                drafts[caller] = draft
            else:
                drafts.pop(caller, None)
        return jsonify({**response, "mode": provider.mode})

    return app

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--practice", action="store_true", help="Use local rules and topic vectors")
    parser.add_argument("--port", type=int, default=51762)
    parser.add_argument("--open", action="store_true", help="Open Chrome after binding the server")
    parser.add_argument("--n8n", action="store_true", help="Route this page through local n8n")
    args = parser.parse_args()
    settings = {} if args.practice else config()
    provider = Gemini(settings) if settings.get("GEMINI_API_KEY") else Practice()
    # Do not log incoming requests, SDK payloads or credentials.
    logging.disable(logging.CRITICAL)
    server = make_server("127.0.0.1", args.port, create_app(provider, args.n8n), threaded=True)
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"Willow Lane | {provider.mode} | {url}", flush=True)
    if args.open:
        chrome = Path(os.environ.get("ProgramFiles", "")) / "Google/Chrome/Application/chrome.exe"
        if chrome.is_absolute() and chrome.is_file():
            subprocess.Popen([str(chrome), url])
        else:
            webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

"""The daily post to @f2bconnect through Meta's Instagram API.

    python3 post.py samples 2026-12-28 [days]   make pictures and captions in out/, posts nothing
    python3 post.py check                       test the token, make today's post in out/, posts nothing
    python3 post.py prepare                     make today's post in out/ if it is still to be made
    python3 post.py publish [image address]     post what "prepare" made

Tokens come from the environment (GitHub secrets) and are never printed.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from content import HERE, Post, caption, choose, marker
from make_image import make

USERNAME = "f2bconnect"
VERSION = "v27.0"
OUT = HERE / "out"


def today() -> date:
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).date()


class ApiError(Exception):
    pass


class Instagram:
    def __init__(self, token: str):
        self.token = token
        # Tokens from Instagram's own login start with IG and work on Instagram's host only.
        self.instagram_login = token.startswith("IG")
        self.base = f"https://graph.{'instagram' if self.instagram_login else 'facebook'}.com/{VERSION}/"

    def call(self, method: str, path: str, **params) -> dict:
        data = urllib.parse.urlencode({**params, "access_token": self.token})
        url = self.base + path
        req = urllib.request.Request(url, data=data.encode(), method="POST") if method == "POST" \
            else urllib.request.Request(f"{url}?{data}")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            # Never show the address: it holds the token.
            try:
                err = json.load(e).get("error", {})
            except ValueError:
                err = {}
            text = f"{path}: HTTP {e.code}, code {err.get('code')}: {err.get('message', '')} {err.get('error_user_msg', '')}"
            if err.get("code") == 190:
                text += "\nThe token is no longer valid. Make a new one on Meta's page and save it as INSTAGRAM_TOKEN."
            raise ApiError(text.replace(self.token, "***")) from None
        except OSError as e:
            raise ApiError(f"{path}: {getattr(e, 'reason', type(e).__name__)}") from None

    def account(self) -> str:
        """The account's id. Stops if the token is for any account other than ours."""
        if self.instagram_login:
            me = self.call("GET", "me", fields="user_id,username")
            found = {me["username"]: str(me["user_id"])}
        else:
            r = self.call("GET", "me/assigned_instagram_accounts", fields="id,username")
            found = {a["username"]: a["id"] for a in r.get("data", [])}
        if USERNAME not in found:
            raise ApiError(f"This token is not for @{USERNAME}. It can use: {', '.join(found) or 'no account'}.")
        return found[USERNAME]

    def recent(self, account: str) -> list[dict]:
        return self.call("GET", f"{account}/media", fields="caption,permalink", limit=100).get("data", [])

    def publish(self, account: str, text: str, image: str = "", video: str = ""):
        what = {"media_type": "REELS", "video_url": video, "share_to_feed": "true"} if video else {"image_url": image}
        box = self.call("POST", f"{account}/media", caption=text, **what)["id"]
        for _ in range(120 if video else 30):
            status = self.call("GET", box, fields="status_code,status")
            if status.get("status_code") == "FINISHED":
                break
            if status.get("status_code") in ("ERROR", "EXPIRED"):
                raise ApiError(f"Instagram refused the {'video' if video else 'image'}: {status.get('status')}")
            time.sleep(5)
        else:
            raise ApiError("Instagram did not finish reading the file in time.")
        self.call("POST", f"{account}/media_publish", creation_id=box)


def posted(items: list[dict], day: date) -> str | None:
    return next((m.get("permalink", "yes") for m in items if marker(day) in (m.get("caption") or "")), None)


def prepare(day: date, used: str, name: str, topic: str | None = None) -> Post:
    """Chooses the post and makes its picture; an item whose photo can't be read is skipped."""
    for _ in range(6):
        p = choose(day, used, topic)
        try:
            if not p.video:
                make(p, OUT / f"{name}.jpg")
        except OSError as e:
            print(f"  {p.ref}: photo not usable ({type(e).__name__}), trying another")
            used += f"[{p.ref}]"
            continue
        (OUT / f"{name}.txt").write_text(caption(p, day), encoding="utf-8")
        return p
    raise ApiError("No usable photo in six tries.")


def main(argv: list[str]) -> int:
    OUT.mkdir(exist_ok=True)
    mode = argv[0] if argv else ""
    try:
        if mode == "samples":
            used = ""
            for i in range(int(argv[2]) if len(argv) > 2 else 7):
                day = date.fromisoformat(argv[1]) + timedelta(days=i)
                p = prepare(day, used, str(day))
                used += f"[{p.ref}]"
                print(day, p.topic, p.ref, p.title, p.video)
            return 0
        if mode not in ("check", "prepare", "publish"):
            print(__doc__)
            return 2
        token = os.environ.get("INSTAGRAM_TOKEN", "").strip()
        if not token:
            raise ApiError("INSTAGRAM_TOKEN is not set.")
        ig, day = Instagram(token), today()
        account = ig.account()
        print(f"The token works for @{USERNAME}.")
        items = ig.recent(account)
        link = posted(items, day)
        if link and mode != "check":
            print(f"Already posted for {day}: {link}")
            return 0
        if mode in ("check", "prepare"):
            p = prepare(day, "".join(m.get("caption") or "" for m in items), "post")
            (OUT / "post.json").write_text(json.dumps({**asdict(p), "day": str(day)}), encoding="utf-8")
            print(f"{'Would post' if mode == 'check' else 'To post'}: {p.topic} {p.ref}")
            if mode == "prepare" and os.environ.get("GITHUB_OUTPUT"):
                with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                    f.write(f"post={'video' if p.video else 'image'}\n")
            return 0
        p = json.loads((OUT / "post.json").read_text(encoding="utf-8"))
        if p["day"] != str(day):
            raise ApiError(f"The prepared post is for {p['day']}, today is {day}.")
        ig.publish(account, (OUT / "post.txt").read_text(encoding="utf-8"), argv[1] if len(argv) > 1 else "", p["video"])
        print(f"Posted for {day}: {posted(ig.recent(account), day) or 'not listed yet'}")
        return 0
    except (ApiError, RuntimeError) as e:
        print(f"::error::{e}" if os.environ.get("GITHUB_ACTIONS") else f"Error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

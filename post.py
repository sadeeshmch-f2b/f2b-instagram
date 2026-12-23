"""The daily posts to @f2bconnect through Meta's Instagram API.

    python3 post.py samples 2026-12-28 [days]   make pictures and captions in out/, posts nothing
    python3 post.py check                       test the token, make all of today's posts in out/, posts nothing
    python3 post.py prepare                     make the next post that is due today, if any, in out/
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

from content import FROM_HOUR, HERE, Post, caption, choose, marker, topics
from make_image import make

USERNAME = "f2bconnect"
VERSION = "v27.0"
OUT = HERE / "out"


def now() -> datetime:
    return datetime.now(timezone(timedelta(hours=5, minutes=30)))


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


def posted(items: list[dict], day: date, slot: int) -> str | None:
    return next((m.get("permalink", "yes") for m in items if marker(day, slot) in (m.get("caption") or "")), None)


def due(items: list[dict], at: datetime) -> list[int]:
    """Today's posts whose time has come and which are not on Instagram yet. A missed one is caught up the same day."""
    day = at.date()
    return [s for s in range(len(topics(day))) if at.hour >= FROM_HOUR[s] and not posted(items, day, s)]


def prepare(day: date, slot: int, used: str, name: str) -> Post | None:
    """Chooses the post and makes its picture; an item whose photo can't be read is skipped.

    A photo with a phone number in it is an advert. The number is covered, but a listing with an
    ordinary photo is used first, if there is one among the next few.
    """
    picture, advert, used_before = OUT / f"{name}.jpg", None, used.count("[")
    for _ in range(8):
        p = choose(day, used, slot=slot)
        if not p:
            break
        if advert and p.topic != advert[0].topic:
            break
        try:
            covered = 0 if p.video else make(p, picture)
        except OSError as e:
            print(f"  {p.ref}: photo not usable ({type(e).__name__}), trying another")
        else:
            if not covered:
                break
            print(f"  {p.ref}: covered a number in the photo, looking for a photo without one")
            advert = advert or (p, picture.read_bytes())
        used, p = f"[{p.ref}]" + used, None
    else:
        p = None
    if advert and (not p or p.topic != advert[0].topic):
        p = advert[0]
        picture.write_bytes(advert[1])
    if not p and used.count("[") > used_before + 7:
        raise ApiError("No usable photo in eight tries.")
    if p:
        (OUT / f"{name}.txt").write_text(caption(p, day, slot), encoding="utf-8")
    return p


def main(argv: list[str]) -> int:
    OUT.mkdir(exist_ok=True)
    mode = argv[0] if argv else ""
    try:
        if mode == "samples":
            used = ""
            for i in range(int(argv[2]) if len(argv) > 2 else 7):
                day = date.fromisoformat(argv[1]) + timedelta(days=i)
                for slot in range(len(topics(day))):
                    p = prepare(day, slot, used, f"{day}-{slot + 1}")
                    if p:
                        used = f"[{p.ref}]" + used
                        print(day, slot + 1, p.topic, p.ref, p.title, p.video)
            return 0
        if mode not in ("check", "prepare", "publish"):
            print(__doc__)
            return 2
        token = os.environ.get("INSTAGRAM_TOKEN", "").strip()
        if not token:
            raise ApiError("INSTAGRAM_TOKEN is not set.")
        ig, at = Instagram(token), now()
        day = at.date()
        account = ig.account()
        print(f"The token works for @{USERNAME}.")
        items = ig.recent(account)
        used = "".join(m.get("caption") or "" for m in items)
        if mode == "check":
            for slot in range(len(topics(day))):
                p = prepare(day, slot, used, f"post-{slot + 1}")
                if p:
                    used = f"[{p.ref}]" + used
                    print(f"Post {slot + 1} from {FROM_HOUR[slot]}:00: {p.topic} {p.ref} {posted(items, day, slot) or '(not posted)'}")
            return 0
        if mode == "prepare":
            for slot in due(items, at):
                p = prepare(day, slot, used, "post")
                if p:
                    break
            else:
                print("Nothing is due now.")
                return 0
            (OUT / "post.json").write_text(json.dumps({**asdict(p), "day": str(day), "slot": slot}), encoding="utf-8")
            print(f"To post, number {slot + 1} of {day}: {p.topic} {p.ref}")
            if os.environ.get("GITHUB_OUTPUT"):
                with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                    f.write(f"post={'video' if p.video else 'image'}\n")
            return 0
        p = json.loads((OUT / "post.json").read_text(encoding="utf-8"))
        slot = p["slot"]
        if p["day"] != str(day):
            raise ApiError(f"The prepared post is for {p['day']}, today is {day}.")
        if link := posted(items, day, slot):
            print(f"Already posted: {link}")
            return 0
        ig.publish(account, (OUT / "post.txt").read_text(encoding="utf-8"), argv[1] if len(argv) > 1 else "", p["video"])
        print(f"Posted number {slot + 1} of {day}: {posted(ig.recent(account), day, slot) or 'not listed yet'}")
        return 0
    except (ApiError, RuntimeError) as e:
        print(f"::error::{e}" if os.environ.get("GITHUB_ACTIONS") else f"Error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

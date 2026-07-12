#!/usr/bin/env python3
"""Extrae tweets públicos de una cuenta de X y los guarda en SQLite.

Uso:
    python3 extract_tweets.py                          # @kumiko_shiraki -> kumiko_shiraki.db
    python3 extract_tweets.py --user otrousuario --db salida.db

Estrategias de extracción (se intentan en orden hasta que una funcione):
  1. API de sindicación de Twitter (sin autenticación, ~últimos 20 tweets)
  2. Instancias públicas de Nitter (HTML, varias páginas si es posible)

Para un histórico completo (los ~6.400 tweets de la cuenta) se necesita
autenticación; en ese caso instala `twscrape` (pip install twscrape),
añade una cuenta con `twscrape add_accounts` y ejecuta con --twscrape.

Requiere solo la biblioteca estándar (urllib, sqlite3, json, re, html).
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sqlite3
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

TWITTER_EPOCH_MS = 1288834974657
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

NITTER_INSTANCES = [
    "https://nitter.net",
    "https://xcancel.com",
    "https://nitter.privacyredirect.com",
    "https://lightbrd.com",
    "https://nitter.space",
]


def snowflake_to_iso(tweet_id: int) -> str:
    """Fecha de creación exacta derivada del ID snowflake."""
    ms = (tweet_id >> 22) + TWITTER_EPOCH_MS
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat()


def http_get(url: str, timeout: int = 25) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")


def open_db(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    schema = Path(__file__).with_name("schema.sql")
    conn.executescript(schema.read_text(encoding="utf-8"))
    return conn


def upsert_profile(conn: sqlite3.Connection, p: dict) -> None:
    conn.execute(
        """INSERT INTO profiles (user_id, screen_name, display_name, bio, location,
                                 url, joined_at, followers, following, tweets_count)
           VALUES (:user_id, :screen_name, :display_name, :bio, :location,
                   :url, :joined_at, :followers, :following, :tweets_count)
           ON CONFLICT(user_id) DO UPDATE SET
             display_name=COALESCE(excluded.display_name, display_name),
             bio=COALESCE(excluded.bio, bio),
             location=COALESCE(excluded.location, location),
             url=COALESCE(excluded.url, url),
             joined_at=COALESCE(excluded.joined_at, joined_at),
             followers=COALESCE(excluded.followers, followers),
             following=COALESCE(excluded.following, following),
             tweets_count=COALESCE(excluded.tweets_count, tweets_count),
             fetched_at=datetime('now')""",
        p,
    )


def upsert_tweet(conn: sqlite3.Connection, t: dict) -> None:
    t.setdefault("lang", None)
    t.setdefault("is_retweet", 0)
    t.setdefault("is_reply", 0)
    t.setdefault("is_self_reply", 0)
    t.setdefault("reply_to_id", None)
    t.setdefault("likes", None)
    t.setdefault("retweets", None)
    t.setdefault("replies", None)
    t.setdefault("views", None)
    t.setdefault("text_complete", 1)
    t.setdefault("created_at", snowflake_to_iso(t["tweet_id"]))
    t.setdefault("permalink", f"https://x.com/i/status/{t['tweet_id']}")
    conn.execute(
        """INSERT INTO tweets (tweet_id, user_id, created_at, text, lang, is_retweet,
                               is_reply, is_self_reply, reply_to_id, likes, retweets,
                               replies, views, permalink, source, text_complete)
           VALUES (:tweet_id, :user_id, :created_at, :text, :lang, :is_retweet,
                   :is_reply, :is_self_reply, :reply_to_id, :likes, :retweets,
                   :replies, :views, :permalink, :source, :text_complete)
           ON CONFLICT(tweet_id) DO UPDATE SET
             text=CASE WHEN excluded.text_complete=1 THEN excluded.text ELSE COALESCE(text, excluded.text) END,
             is_reply=MAX(is_reply, excluded.is_reply),
             is_self_reply=MAX(is_self_reply, excluded.is_self_reply),
             reply_to_id=COALESCE(excluded.reply_to_id, reply_to_id),
             likes=COALESCE(excluded.likes, likes),
             retweets=COALESCE(excluded.retweets, retweets),
             replies=COALESCE(excluded.replies, replies),
             views=COALESCE(excluded.views, views),
             text_complete=MAX(text_complete, excluded.text_complete),
             fetched_at=datetime('now')""",
        t,
    )
    for tag in re.findall(r"#(\w+)", t.get("text") or ""):
        conn.execute(
            "INSERT OR IGNORE INTO hashtags (tweet_id, tag) VALUES (?, ?)",
            (t["tweet_id"], tag),
        )


# --------------------------------------------------------------------------
# Estrategia 1: API de sindicación (sin autenticación)
# --------------------------------------------------------------------------

def fetch_syndication(screen_name: str) -> tuple[dict | None, list[dict]]:
    url = f"https://syndication.twitter.com/srv/timeline-profile/screen-name/{screen_name}"
    page = http_get(url)
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>',
                  page, re.S)
    if not m:
        raise RuntimeError("La respuesta de sindicación no contiene __NEXT_DATA__")
    data = json.loads(m.group(1))
    entries = (data.get("props", {}).get("pageProps", {})
                   .get("timeline", {}).get("entries", []))
    profile = None
    tweets = []
    for e in entries:
        tw = e.get("content", {}).get("tweet")
        if not tw:
            continue
        user = tw.get("user", {})
        if profile is None and user:
            profile = {
                "user_id": int(user.get("id_str", 0)) or None,
                "screen_name": user.get("screen_name", screen_name),
                "display_name": user.get("name"),
                "bio": user.get("description"),
                "location": user.get("location"),
                "url": None,
                "joined_at": None,
                "followers": user.get("followers_count"),
                "following": user.get("friends_count"),
                "tweets_count": user.get("statuses_count"),
            }
        tweets.append({
            "tweet_id": int(tw["id_str"]),
            "user_id": int(user.get("id_str", 0)),
            "text": tw.get("full_text") or tw.get("text"),
            "lang": tw.get("lang"),
            "is_retweet": 1 if tw.get("retweeted_status") else 0,
            "is_reply": 1 if tw.get("in_reply_to_status_id_str") else 0,
            "is_self_reply": 1 if (tw.get("in_reply_to_screen_name") or "").lower()
                                  == screen_name.lower() else 0,
            "reply_to_id": int(tw["in_reply_to_status_id_str"])
                           if tw.get("in_reply_to_status_id_str") else None,
            "likes": tw.get("favorite_count"),
            "retweets": tw.get("retweet_count"),
            "replies": tw.get("reply_count"),
            "views": None,
            "permalink": f"https://x.com/{screen_name}/status/{tw['id_str']}",
            "source": "syndication",
        })
    return profile, tweets


# --------------------------------------------------------------------------
# Estrategia 2: Nitter (HTML público)
# --------------------------------------------------------------------------

def parse_nitter_stat(block: str, icon: str) -> int | None:
    m = re.search(rf'icon-{icon}"></span>\s*([\d,.]+)', block)
    return int(m.group(1).replace(",", "").replace(".", "")) if m else None


def parse_nitter_page(page: str, screen_name: str, base: str) -> list[dict]:
    items = re.findall(r'<div class="timeline-item[^"]*">(.*?)</div>\s*(?=<div class="timeline-item|<div class="show-more)',
                       page, re.S)
    tweets = []
    for block in items:
        link = re.search(rf'href="/{screen_name}/status/(\d+)', block)
        if not link:
            continue
        tid = int(link.group(1))
        body = re.search(r'<div class="tweet-content[^"]*"[^>]*>(.*?)</div>', block, re.S)
        text = html.unescape(re.sub(r"<[^>]+>", "", body.group(1))).strip() if body else None
        # Nitter marca las respuestas con "replying-to"; es auto-respuesta (hilo)
        # si el destinatario es la propia cuenta.
        replying = re.search(r'<div class="replying-to">(.*?)</div>', block, re.S)
        is_reply = 1 if replying else 0
        is_self = 1 if replying and f"@{screen_name.lower()}" in replying.group(1).lower() else 0
        tweets.append({
            "tweet_id": tid,
            "user_id": 0,  # se corrige después con el perfil
            "text": text,
            "is_retweet": 1 if "retweet-header" in block else 0,
            "is_reply": is_reply,
            "is_self_reply": is_self,
            "likes": parse_nitter_stat(block, "heart"),
            "retweets": parse_nitter_stat(block, "retweet"),
            "replies": parse_nitter_stat(block, "comment"),
            "permalink": f"https://x.com/{screen_name}/status/{tid}",
            "source": f"nitter:{base}",
        })
    return tweets


def fetch_nitter(screen_name: str) -> tuple[dict | None, list[dict]]:
    last_err: Exception | None = None
    for base in NITTER_INSTANCES:
        tweets: dict[int, dict] = {}
        # with_replies incluye las auto-respuestas con las que la cuenta amplía
        # sus publicaciones (hilos); la portada solo trae los tweets raíz.
        for path in (f"/{screen_name}", f"/{screen_name}/with_replies"):
            try:
                page = http_get(f"{base}{path}")
            except Exception as e:  # noqa: BLE001 - probamos la siguiente instancia
                last_err = e
                continue
            for t in parse_nitter_page(page, screen_name, base):
                tweets.setdefault(t["tweet_id"], t)
        if tweets:
            return None, list(tweets.values())
    if last_err:
        raise last_err
    return None, []


def resolve_threads(conn: sqlite3.Connection) -> None:
    """Rellena thread_root_id siguiendo la cadena de auto-respuestas."""
    conn.execute("UPDATE tweets SET thread_root_id = tweet_id WHERE is_self_reply = 0")
    conn.execute(
        """WITH RECURSIVE chain(root_id, tweet_id) AS (
               SELECT tweet_id, tweet_id FROM tweets WHERE is_self_reply = 0
               UNION ALL
               SELECT chain.root_id, t.tweet_id
               FROM tweets t JOIN chain ON t.reply_to_id = chain.tweet_id
               WHERE t.is_self_reply = 1
           )
           UPDATE tweets SET thread_root_id =
               (SELECT root_id FROM chain WHERE chain.tweet_id = tweets.tweet_id)
           WHERE is_self_reply = 1"""
    )


# --------------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--user", default="kumiko_shiraki")
    ap.add_argument("--db", default=None, help="Ruta del .db (por defecto <user>.db)")
    args = ap.parse_args()

    db_path = Path(args.db) if args.db else Path(__file__).with_name(f"{args.user}.db")
    conn = open_db(db_path)

    profile, tweets = None, []
    errors = []
    for name, fn in (("syndication", fetch_syndication), ("nitter", fetch_nitter)):
        try:
            profile, tweets = fn(args.user)
            if tweets:
                print(f"[ok] {name}: {len(tweets)} tweets")
                break
        except Exception as e:  # noqa: BLE001
            errors.append(f"{name}: {e}")

    if not tweets:
        print("No se pudo extraer ningún tweet:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1

    with conn:
        if profile and profile.get("user_id"):
            upsert_profile(conn, profile)
            uid = profile["user_id"]
        else:
            row = conn.execute("SELECT user_id FROM profiles WHERE screen_name=?",
                               (args.user,)).fetchone()
            uid = row[0] if row else 0
        for t in tweets:
            t["user_id"] = t["user_id"] or uid
            upsert_tweet(conn, t)
        resolve_threads(conn)

    n = conn.execute("SELECT COUNT(*) FROM tweets").fetchone()[0]
    print(f"Base de datos {db_path.name}: {n} tweets almacenados en total.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

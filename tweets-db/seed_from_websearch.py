#!/usr/bin/env python3
"""Siembra la BD con los datos de @kumiko_shiraki verificables vía búsqueda web.

Este entorno no tiene acceso de red a x.com ni a sus espejos, así que estos
registros provienen de resultados de buscadores (julio 2026). Los textos
marcados con text_complete=0 son fragmentos truncados por el buscador;
`extract_tweets.py` los completará al ejecutarse con red, sin duplicarlos
(upsert por tweet_id).
"""

from pathlib import Path

from extract_tweets import (open_db, resolve_threads, snowflake_to_iso,
                            upsert_profile, upsert_tweet)

USER_ID = 147139580  # ID numérico de la cuenta (fuente: twfan.net/user/147139580)
SCREEN = "kumiko_shiraki"

PROFILE = {
    "user_id": USER_ID,
    "screen_name": SCREEN,
    "display_name": "しらき@パワポ図解",
    "bio": ("Claude/ChatGPT/NotebookLMのAI仕事術を発信。MdNから書籍3冊出版。"
            "BIG4出身の公認会計士。シンガポール在住の会社経営者・2児の母。"
            "AI・素材情報は note.com/kumiko_shiraki（検索結果からの再構成・aproximado）"),
    "location": "Singapore",
    "url": "https://note.com/kumiko_shiraki",
    "joined_at": "2010-05",
    "followers": 68200,   # aproximado (otra fuente: ~72.216)
    "following": None,
    "tweets_count": 6364,
}

# (tweet_id, texto, text_complete)
TWEETS = [
    (1349280175826083840, None, 0),
    (1374103706384306177, None, 0),
    (1409062950040604676,
     "「FDR.」のフリー素材がお洒落すぎて、どこからDLすれば良い…", 0),
    (1428645343848185860, None, 0),
    (1572149273558650883, None, 0),
    (1316302955402817537,
     "安藤広大先生（@ikuve）の『できる課長は「これ」をやらない！』パワポ図解です♪ "
     "課長に限らず、社長以外の中間管理職全員が対象です。会社組織が機能しない時、"
     "各部門のリーダーが役割と責任を自覚して言動を修正すれば組織が回り始め、"
     "そのリーダーは出世する。組織で働く全ての人にお勧めの本！ https://t.co/S23CtKuqzk", 1),
    (1462707547270377478,
     "【ダサポの直し方③】 パワポを洗練させる三角矢印の作り方。", 0),
    (1523227172735184898,
     "【アメコミ風のパワポを作ろう…", 0),
    (1524676845265903616, None, 0),
    (1570699699958714368,
     "デジタル庁の活動報告書が美しすぎ…全ての官公庁パワポが…", 0),
    (1571847625766498310,
     "オシャレ素材がほしい人は必見です…", 0),
    (1587731472727035905, None, 0),
    (1600086181114679296,
     "デジタル庁のウェブデザインガイド…", 0),
    (2043487204622877183,
     "【Claude × NotebookLM】お洒落な動画が作れる神連携（ClaudeとNotebookLMを"
     "組み合わせて研修動画を作るワークフローの紹介）", 0),
    (2065584941157458256,
     "NotebookLMで目の錯覚みたいなアイソメトリックのスライドは作れるのか（検証ポスト）", 0),
]


def main() -> None:
    db = Path(__file__).with_name(f"{SCREEN}.db")
    conn = open_db(db)
    with conn:
        upsert_profile(conn, PROFILE)
        for tid, text, complete in TWEETS:
            upsert_tweet(conn, {
                "tweet_id": tid,
                "user_id": USER_ID,
                "text": text,
                "created_at": snowflake_to_iso(tid),
                "permalink": f"https://x.com/{SCREEN}/status/{tid}",
                "source": "websearch",
                "text_complete": complete,
            })
        resolve_threads(conn)
    n = conn.execute("SELECT COUNT(*) FROM tweets").fetchone()[0]
    print(f"{db.name}: perfil + {n} tweets sembrados.")


if __name__ == "__main__":
    main()

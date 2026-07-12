-- Esquema de la base de datos de tweets de @kumiko_shiraki
-- SQLite 3

PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS profiles (
    user_id        INTEGER PRIMARY KEY,          -- ID numérico de la cuenta en X
    screen_name    TEXT NOT NULL UNIQUE,         -- @handle
    display_name   TEXT,                         -- Nombre visible
    bio            TEXT,
    location       TEXT,
    url            TEXT,
    joined_at      TEXT,                         -- Fecha de alta en X (ISO 8601)
    followers      INTEGER,
    following      INTEGER,
    tweets_count   INTEGER,
    fetched_at     TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS tweets (
    tweet_id       INTEGER PRIMARY KEY,          -- ID snowflake del tweet
    user_id        INTEGER NOT NULL REFERENCES profiles(user_id),
    created_at     TEXT,                         -- Derivado del snowflake o del scrape (ISO 8601 UTC)
    text           TEXT,                         -- Texto completo del tweet
    lang           TEXT,
    is_retweet     INTEGER NOT NULL DEFAULT 0,
    is_reply       INTEGER NOT NULL DEFAULT 0,
    is_self_reply  INTEGER NOT NULL DEFAULT 0,   -- 1 si responde a un tweet propio (hilo)
    reply_to_id    INTEGER,                      -- tweet_id al que responde, si aplica
    thread_root_id INTEGER,                      -- tweet raíz del hilo (él mismo si no es respuesta)
    likes          INTEGER,
    retweets       INTEGER,
    replies        INTEGER,
    views          INTEGER,
    permalink      TEXT,                         -- URL canónica del tweet
    source         TEXT NOT NULL,                -- Origen del dato: 'syndication', 'nitter', 'websearch', etc.
    text_complete  INTEGER NOT NULL DEFAULT 1,   -- 0 si el texto está truncado/parcial
    fetched_at     TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS media (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    tweet_id   INTEGER NOT NULL REFERENCES tweets(tweet_id) ON DELETE CASCADE,
    kind       TEXT,                             -- photo | video | gif
    url        TEXT NOT NULL,
    UNIQUE (tweet_id, url)
);

CREATE TABLE IF NOT EXISTS hashtags (
    tweet_id   INTEGER NOT NULL REFERENCES tweets(tweet_id) ON DELETE CASCADE,
    tag        TEXT NOT NULL,
    PRIMARY KEY (tweet_id, tag)
);

CREATE INDEX IF NOT EXISTS idx_tweets_created ON tweets (created_at);
CREATE INDEX IF NOT EXISTS idx_tweets_user    ON tweets (user_id, created_at);

-- Hilos reconstruidos: cada tweet con su raíz y profundidad, en orden de lectura.
-- La cuenta añade mucha información respondiéndose a sí misma, así que esta
-- vista es la forma natural de leer su contenido completo.
CREATE VIEW IF NOT EXISTS threads AS
WITH RECURSIVE chain(root_id, tweet_id, depth) AS (
    SELECT tweet_id, tweet_id, 0
    FROM tweets
    WHERE is_self_reply = 0
    UNION ALL
    SELECT chain.root_id, t.tweet_id, chain.depth + 1
    FROM tweets t
    JOIN chain ON t.reply_to_id = chain.tweet_id
    WHERE t.is_self_reply = 1
)
SELECT c.root_id, c.depth, t.tweet_id, t.created_at, t.text, t.likes, t.permalink
FROM chain c JOIN tweets t USING (tweet_id)
ORDER BY c.root_id, c.depth;

-- Vista de análisis rápido: tweets por año
CREATE VIEW IF NOT EXISTS tweets_by_year AS
SELECT substr(created_at, 1, 4) AS year, COUNT(*) AS n
FROM tweets GROUP BY 1 ORDER BY 1;

# BD de tweets de @kumiko_shiraki

Extracción y análisis de los tweets públicos de
[しらき@パワポ図解 (@kumiko_shiraki)](https://x.com/kumiko_shiraki) en una base
de datos SQLite.

## Contenido

| Archivo | Descripción |
|---|---|
| `schema.sql` | Esquema SQLite: `profiles`, `tweets`, `media`, `hashtags` + vista `tweets_by_year` |
| `extract_tweets.py` | Extractor principal (sindicación de Twitter → Nitter como respaldo). Solo biblioteca estándar de Python 3. |
| `seed_from_websearch.py` | Siembra inicial con los datos verificables vía buscadores |
| `kumiko_shiraki.db` | La base de datos (perfil + 10 tweets sembrados) |

## Uso

```bash
cd tweets-db
python3 extract_tweets.py                 # actualiza kumiko_shiraki.db
python3 extract_tweets.py --user otro --db otro.db
```

El script hace *upsert* por `tweet_id`: se puede ejecutar repetidamente (p. ej.
con cron) para acumular el histórico sin duplicados. Los textos parciales
(`text_complete = 0`) se reemplazan automáticamente cuando llega el texto
completo.

Consultas de ejemplo:

```sql
SELECT * FROM tweets_by_year;                          -- actividad por año
SELECT text, likes FROM tweets ORDER BY likes DESC;    -- más populares
SELECT tag, COUNT(*) FROM hashtags GROUP BY tag;       -- hashtags frecuentes
```

## Perfil de la cuenta (análisis)

- **Nombre:** しらき@パワポ図解 (Shiraki @ diagramas de PowerPoint) — ID `147139580`
- **Temática:** diseño de presentaciones/figuras en PowerPoint y, más
  recientemente, flujos de trabajo con IA (Claude, ChatGPT, NotebookLM)
- **Perfil:** contadora pública certificada (ex BIG4), autora de 3 libros con
  la editorial MdN, empresaria residente en Singapur
- **Alcance:** ~68.200 seguidores, ~6.364 posts, en X desde mayo de 2010
- **Evolución observable en los tweets sembrados:** 2020–2022 centrado en
  técnicas de PowerPoint y recursos de diseño (Agencia Digital de Japón,
  materiales gratuitos); 2026 centrado en integraciones de IA
  (Claude × NotebookLM para generar vídeos y diapositivas)

## Limitación de este entorno

La política de red de esta sesión bloquea `x.com`, `syndication.twitter.com`,
las instancias de Nitter y cualquier fetch web genérico, por lo que **la BD se
sembró únicamente con lo verificable vía búsqueda web** (10 tweets, varios con
texto truncado). Para completar la extracción:

1. **Últimos ~20 tweets sin autenticación:** ejecutar `extract_tweets.py` en
   una máquina con acceso a internet.
2. **Histórico completo (~6.400 tweets):** requiere autenticación en X.
   Opciones: `pip install twscrape` (con una cuenta de X), o exportar el
   archivo oficial de la cuenta si es propia. Los datos se insertan en el
   mismo esquema.

Las fechas `created_at` se derivan del ID snowflake del tweet
(`(id >> 22) + 1288834974657` ms desde época Unix), por lo que son exactas
incluso para los tweets con texto parcial.

# Plan: Extracción de los 236 newsletters de alfredoenrione.com y creación de una skill

**Objetivo:** extraer las 236 ediciones del newsletter *"Better Boards, Better Value"* de Alfredo Enrione, organizarlas como corpus de conocimiento y destilar su estilo, para empaquetar todo como una skill de Claude (conocimiento + estilo) en un **repositorio nuevo dedicado**.

**Uso:** personal / estudio privado. El contenido es propiedad intelectual de Alfredo Enrione: el corpus no debe publicarse, redistribuirse ni comercializarse. El repositorio nuevo debe ser **privado**.

---

## Fase 0 — Prerrequisitos (acciones tuyas)

Estas dos cosas bloquean todo lo demás:

1. **Habilitar red hacia el sitio.** El proxy del entorno rechaza hoy las conexiones a `alfredoenrione.com` (CONNECT 403). En claude.ai/code → configuración del *environment* de esta sesión → política de red, agregar:
   - `alfredoenrione.com` (y `www.alfredoenrione.com`)
   - `web.archive.org` (plan B si el sitio bloquea el scraping)
   - El dominio del CDN de imágenes si se quieren descargar imágenes (se identifica en Fase 1).
2. **Crear el repositorio nuevo** (sugerencia: `mavillal/enrione-newsletter-skill`, **privado**) y agregarlo a la sesión con `add_repo`.

## Fase 1 — Reconocimiento (≈1 sesión corta)

Antes de escribir el scraper, entender el sitio:

- Identificar la plataforma (WordPress, Ghost, Squarespace, Framer, etc.) mirando el HTML de la home.
- Buscar la vía de enumeración más barata, en este orden:
  1. `sitemap.xml` / `sitemap_index.xml` — ideal: lista completa de URLs sin paginar.
  2. Feed RSS/Atom (`/feed`, `/rss`) — suele traer solo las últimas N ediciones, sirve para validar formato.
  3. API del CMS (ej. WordPress REST `/wp-json/wp/v2/posts?per_page=100` devuelve título+fecha+HTML ya limpio, sin scraping).
  4. Página de archivo/blog con paginación.
- **Entregable:** `data/urls.json` con las 236 URLs + título + fecha, verificado contra el conteo esperado (236). Si aparecen más o menos, se reporta la discrepancia antes de seguir.

**Contingencia anti-bot:** el sitio devuelve 403 a fetchers simples. Escalera de intentos:
1. `curl`/requests con User-Agent de navegador real y cookies.
2. Playwright con el Chromium preinstalado del entorno (renderiza JS y pasa retos básicos de Cloudflare).
3. Wayback Machine (`web.archive.org`) para las ediciones que sigan bloqueadas.
4. Último recurso: exportación manual tuya (CMS export, emails o copiar/pegar) de las ediciones faltantes.

## Fase 2 — Extracción (≈1–2 sesiones)

- Script Python (`scripts/scrape.py`) que descarga cada URL y guarda el **HTML crudo** en `data/raw/NNN-slug.html`.
- Comportamiento respetuoso y robusto:
  - 1 request cada 2–3 segundos (236 páginas ≈ 10–15 min).
  - Reintentos con backoff exponencial; registro de fallos en `data/failures.json`.
  - **Idempotente/reanudable:** salta lo ya descargado, para poder correrlo en varias sesiones.
- Guardar crudo primero y parsear después: si el parser cambia, no hay que re-scrapear.

## Fase 3 — Parseo y normalización (≈1 sesión)

- Script `scripts/parse.py`: HTML → Markdown limpio (sin navegación, footers, CTAs de suscripción).
- Un archivo por edición en `corpus/NNN-slug.md` con frontmatter YAML:

  ```yaml
  ---
  numero: 142
  titulo: "..."
  fecha: 2024-03-12
  url: https://alfredoenrione.com/...
  temas: []        # se llena en Fase 4
  frameworks: []   # se llena en Fase 4
  ---
  ```

- **QA automático:** conteo = 236, sin archivos vacíos ni duplicados, fechas monotónicas, longitud plausible (son lecturas de ~3 minutos: ~400–900 palabras; los outliers se revisan a mano).

## Fase 4 — Organización del conocimiento (≈1–2 sesiones)

Convertir 236 archivos sueltos en un corpus navegable:

- **Taxonomía de temas** de gobierno corporativo emergente del propio contenido (ej.: composición del directorio, rol del presidente, relación directorio-CEO, sucesión, comités, riesgo, ética y conflictos de interés, familia empresaria, transformación digital/IA en directorios…). Clasificación asistida por Claude en lotes, revisando una muestra a mano.
- **Índices generados:**
  - `INDEX.md` — tabla maestra: número, fecha, título, temas, resumen de 1 línea.
  - `indices/por-tema.md` — ediciones agrupadas por tema.
  - `indices/frameworks.md` — catálogo de frameworks, modelos y listas accionables que Enrione propone, con referencia a la edición de origen.
  - Resumen de 2–3 frases por edición (en el frontmatter o en el índice) para búsqueda rápida sin leer el corpus completo.

## Fase 5 — Destilación de estilo (≈1 sesión)

Análisis transversal del corpus para producir `style/GUIA-ESTILO.md`:

- **Estructura recurrente** de cada edición (gancho/anécdota → tensión o pregunta provocadora → evidencia/experiencia → framework o idea accionable → cierre con pregunta para el directorio).
- **Voz:** tono, persona, largo de frases y párrafos, uso de preguntas retóricas, anécdotas de directorio, datos y citas.
- **Recursos retóricos** y muletillas características; qué evita (jerga académica, etc.).
- 3–5 ediciones completas anotadas como ejemplos canónicos en `style/ejemplos/`.

## Fase 6 — Empaquetado de la skill (≈1 sesión)

Estructura del repo nuevo, con *progressive disclosure* (la skill carga poco por defecto y profundiza bajo demanda):

```
enrione-newsletter-skill/          (repo privado)
├── .claude/skills/better-boards/
│   ├── SKILL.md                   # punto de entrada: qué sabe, cómo buscar, cómo escribir con el estilo
│   ├── INDEX.md                   # índice maestro de las 236 ediciones
│   ├── indices/                   # por tema, frameworks
│   ├── style/                     # guía de estilo + ejemplos anotados
│   └── corpus/                    # 236 .md con frontmatter
├── scripts/                       # scrape.py, parse.py, qa.py
├── data/                          # raw HTML, urls.json (gitignored si pesa mucho)
└── README.md                      # uso, aviso de propiedad intelectual
```

`SKILL.md` cubre dos modos de uso:
1. **Consulta** — "¿qué dice Enrione sobre sucesión del CEO?" → buscar en índices → leer las ediciones relevantes del corpus.
2. **Escritura** — generar contenido con la estructura y voz del newsletter usando `style/` + ejemplos canónicos, dejando claro que es *inspirado en* y para uso privado.

## Fase 7 — Validación

- QA de completitud (236/236, fallos documentados si el plan B tampoco alcanzó).
- Prueba de la skill con 5–10 preguntas reales de gobierno corporativo y 1–2 generaciones de texto al estilo, comparando contra ediciones reales.

---

## Riesgos y mitigaciones

| Riesgo | Mitigación |
|---|---|
| El 403 persiste incluso con Playwright (Cloudflare estricto) | Escalera de fallbacks de Fase 1; Wayback Machine; exportación manual |
| El conteo real no es 236 (páginas no listadas, ediciones solo por email) | Reconciliar sitemap vs. archivo vs. RSS; reportar diferencia antes de parsear |
| HTML inconsistente entre ediciones antiguas y nuevas (rediseños) | Guardar crudo + parser por variantes + QA de longitud |
| Contexto: 236 ediciones no caben juntas en una conversación | Índices + resúmenes; la skill lee ediciones puntuales, nunca el corpus entero |
| Propiedad intelectual | Repo privado, uso personal, sin republicación; aviso en README y SKILL.md |

## Esfuerzo estimado

| Fase | Estimación |
|---|---|
| 0. Prerrequisitos (tú) | 10–15 min |
| 1. Reconocimiento | 0.5 sesión |
| 2. Extracción | 1–2 sesiones (scrape ~15 min si la red coopera) |
| 3. Parseo + QA | 1 sesión |
| 4. Organización del conocimiento | 1–2 sesiones |
| 5. Estilo | 1 sesión |
| 6. Skill | 1 sesión |
| 7. Validación | 0.5 sesión |

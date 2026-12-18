# Cypher

A context layer for hip-hop listeners. Cypher explains the cultural references in hip-hop lyrics (people, places, events, brands, religion, slang) to listeners who didn't grow up inside that culture.

Open a track and read the original lyrics next to a Russian translation. Underlined phrases open a short note: what the slang means, who a name is, where a place is. A bracket in the margin marks a run of lines with a breakdown: the wordplay in it, what it means, and what is between the lines. All of this content is in Russian; the interface itself switches between English and Russian.

The translations and explanations are written by AI (Google's Gemini, free tier) once per track and stored, so every later reader gets them straight from the database. Only admins add songs and start generation, and only admins edit what the AI wrote. Readers don't write annotations: Cypher is an edited reading guide, not a crowd-sourced lyrics wiki.

Guests can read everything. Logged-in users can also:
- keep private collections of tracks, terms and single phrases
- mark a breakdown as "still unclear", which puts it on the admins' review list

Built with Django + Django REST Framework + PostgreSQL, a Vue 3 + TypeScript frontend, a background worker for AI jobs, all in Docker Compose. There's also an optional Spotify extension.

This is a study project. Lyrics come from [LRCLIB](https://lrclib.net), an open lyrics database, at runtime. They are cached in the database and never committed to this repository.

## Data model

| Model | Main fields | Notes |
|---|---|---|
| `Artist` | name, city_region, active_since, bio | |
| `Album` | title, release_year, artist → Artist, overview, overview_status | Songs imported without an album go under "Singles" |
| `Track` | title, album → Album, track_number, duration_seconds, lrclib_id, translation_status, breakdown_status | Each status: none / queued / running / done / failed |
| `Lyrics` | track ↔ Track (one-to-one), synced_lrc, plain_text, is_instrumental | Fetched from LRCLIB on first view |
| `LineTranslation` | track → Track, line_index, text | The Russian translation of one lyric line; unique per (track, line) |
| `Term` | name, type, explanation, explanation_ru, sources, status, notes | The glossary. type: slang / person / place / event / brand / religion / other; status: ai_generated / reviewed |
| `Phrase` | track → Track, line_index, seconds, original, translated, note, term → Term (optional), origin | A fragment of one line with a Russian note; origin says which generation step wrote it |
| `Passage` | track → Track, first_line, last_line, seconds, first_line_text, wordplay, meaning, interpretation | A breakdown of a run of lines; passages of a track don't overlap |
| `GenerationJob` | track → Track, requested_by → User, step, status, error, timestamps | The worker's queue; step: full / translation / breakdown; one active job per track |
| `Collection` | owner → User, name, description, is_default | Every user gets a "Favorites" collection at signup |
| `CollectionItem` | collection → Collection, track → Track **or** term → Term **or** phrase → Phrase | Exactly one target; no duplicates |
| `UnclearMark` | user → User, passage → Passage | A reader's "still unclear" mark; one per user and passage |
| `User`, `Token` | Django's user and DRF's auth token | |

## How generation works

1. An admin imports a song from LRCLIB (or opens a seeded one) and presses **Translate**, or one of the regenerate buttons. The API answers `202` and queues a `GenerationJob` with a step: `translation`, `breakdown` or `full` (both, translation first).
2. The `worker` service picks the job up and runs each step as its own Gemini request, with a fixed JSON answer shape:
   - **Translation** (`gemini-3.5-flash-lite` by default): a Russian line for every lyric line, plus short notes on the slang phrases the translation had to bend.
   - **Breakdown** (`gemini-3.8-flash` by default): passages with wordplay, meaning and interpretation, and glossary terms tied to the exact words in a line. The names of terms already in the glossary are sent along, so they are reused.
3. Every item is checked before saving:
   - the line exists, and the quoted fragment really appears in it
   - the translated words really appear in that line's translation (otherwise they are dropped and the note stays)
   - overlapping phrases on one line and overlapping passages are trimmed to the first
   - each term keeps only source URLs that actually open
   
   A term an admin has reviewed is never overwritten.
4. A step replaces only what it made before. Before regenerating, the site shows how many saved phrases and unclear marks would be deleted and asks to confirm.
5. The track page checks every 3 seconds while a job runs, then reloads. Everyone after that reads the result from the database.

Two models because the jobs differ: translating every line is long but simple, so the cheaper model with its larger free quota does it; breakdowns need judgment about wordplay and culture, so the stronger model does fewer, harder calls.

Without `GEMINI_API_KEY`, generate answers `503 AI generation isn't configured`. Everything else works, including the seeded album: DNA., YAH. and FEEL. ship with breakdowns, and five tracks ship with phrase notes.

The free Gemini tier is enough for this. Grounding with Google Search isn't included in the free tier, so Gemini writes from its own knowledge and the source check above catches made-up links. Free daily limits are small and differ per model and project (check yours in AI Studio). When the quota runs out, the job fails with "Gemini's free quota is used up for now" and can be retried the next day. When Google answers that a model is overloaded (503), the request is retried once after 60 seconds before the step fails with "Gemini is busy right now". Only one retry, because failed attempts still count against the free daily request limit.

## Architecture

```
 browser / Postman / Spotify
            |
            | http://localhost:8080
            v
 +----------------------- network: cypher-net -------------------------+
 |                                                                     |
 |  frontend (nginx)  --/api/-->  backend (gunicorn, :8000)  --+       |
 |  serves the Vue app            Django + DRF                 |       |
 |                                                             v       |
 |                     worker  ----------------------------->  db      |
 |                     manage.py run_worker                 postgres:16 |
 |                     polls GenerationJob, calls Gemini     (pgdata)   |
 |                     and LRCLIB                                       |
 +---------------------------------------------------------------------+
```

- **backend**: custom image (`backend/Dockerfile`, `python:3.12-slim`, non-root user). `entrypoint.sh` applies migrations, seeds the database if it is empty, collects static files (served by WhiteNoise), then starts gunicorn. It has a healthcheck on `/api/`.
- **worker**: the same image, started with `python manage.py run_worker`. It waits for the backend to be healthy (so migrations have run), requeues jobs a crash left `running`, then claims queued jobs one at a time with `SELECT … FOR UPDATE SKIP LOCKED`.
- **db**: `postgres:16` with a `pg_isready` healthcheck. Its port is not published; only the backend and worker reach it, at host `db`.
- **frontend**: nginx serving the built Vue app and proxying `/api/` to the backend, so the browser sees one origin and Django needs no CORS settings.
- **pgdata**: a named volume. `docker compose down` keeps it; `docker compose down -v` deletes it.

## Run it

Requirements: Docker Desktop (or Docker Engine) with Compose v2.

```bash
git clone <repo-url> cypher
cd cypher
cp .env.example .env        # set real values; GEMINI_API_KEY is optional
docker compose up --build
```

On the first start the backend applies migrations and seeds Kendrick Lamar's *DAMN.*: its 14 tracks with their LRCLIB ids, plus the glossary terms, phrases and breakdowns in the seed file.

| URL | What |
|---|---|
| http://localhost:8080/ | The app |
| http://localhost:8080/api/docs/ | Swagger UI (use **Authorize** with `Token <key>`) |
| http://localhost:8080/api/schema/ | OpenAPI 3 schema |
| http://localhost:8000/admin/ | Django admin |

Admins are regular Django superusers. There are no demo accounts:

```bash
docker compose exec backend python manage.py createsuperuser
```

Useful commands:

```bash
docker compose ps                                     # status + health of every service
docker compose logs -f worker                         # watch generation jobs
docker compose exec backend python manage.py test     # run the backend test suite
docker compose down -v                                # stop and delete the database volume
```

## Environment variables

All configuration comes from `.env` in the project root (not committed; `.env.example` is the template).

| Variable | Used by | Example | Purpose |
|---|---|---|---|
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | db, backend, worker | `cypher` | Database name, user and password |
| `DB_HOST`, `DB_PORT` | backend, worker | `db`, `5432` | Where Django finds PostgreSQL |
| `DJANGO_SECRET_KEY` | backend, worker | long random string | Django's signing key. Required |
| `DJANGO_DEBUG` | backend, worker | `1` | `1`/`true` turns debug mode on |
| `DJANGO_ALLOWED_HOSTS` | backend, worker | `localhost,127.0.0.1` | Host names Django will serve |
| `GEMINI_API_KEY` | backend, worker | `AIza…` | Enables AI generation. Get a free key at [Google AI Studio](https://aistudio.google.com/apikey); leave empty to run without it |
| `GEMINI_TRANSLATION_MODEL` | backend, worker | `gemini-3.5-flash-lite` | The model for the translation step |
| `GEMINI_BREAKDOWN_MODEL` | backend, worker | `gemini-3.8-flash` | The model for the breakdown step. If its free daily quota runs out, point it at `gemini-3.5-flash-lite` for the day |

## API, Swagger and Postman

The full endpoint reference is in [docs/API.md](docs/API.md). The API authenticates with DRF tokens: send `Authorization: Token <key>`, where the key comes from signup or login. Lists are paginated (`?page=`, `?page_size=` up to 100) and take `?search=` and `?ordering=`. Every error has the shape `{"detail": "...", "errors": {field: [...]}}`.

`postman/` holds the collection (75 requests in 7 folders) and the **Cypher Local** environment (`base_url = http://localhost:8080`). The run:
1. signs up a fresh user and keeps its token
2. walks through the catalog with its translations, phrases and passages, staff-only edits, import and generation, collections with saved phrases and unclear marks, and error cases
3. deletes what it created, including that user

Staff-only requests need a superuser: create one, then put its credentials in the environment's `admin_username` / `admin_password`. Without them those 21 requests are skipped, so a plain run still passes. Requests that need a phrase or a passage are skipped when the first seeded track has none.

```bash
npx newman run postman/cypher.postman_collection.json -e postman/cypher.postman_environment.json
```

## Seed data

Seed files live in `backend/catalog/seed_data/`, one JSON file per album, with each track's LRCLIB id but no lyrics. `python manage.py seed` loads them only when the database is empty.

A seed file carries the album's glossary terms, phrases and breakdowns, but never line translations. A full translation of a song's lyrics is a derivative of the lyrics, which this repository doesn't hold, so translations live only in a running database: an admin presses **Translate** on a track to make them. Seeded tracks that have breakdowns start with `breakdown_status` done; the rest start at none. Every seeded track starts with `translation_status` none.

`python manage.py export_seed --album <id> --output <file>` writes an album's current breakdowns and phrases back into that format, so an edited album can be shipped as the new seed.

## Frontend

The Vue app in `frontend/`.

| Route | Who | What |
|---|---|---|
| `/` | everyone | Albums, with search, sorting and pages |
| `/albums/:id` | everyone | Album briefing and its tracks with their breakdown state |
| `/artists/:id` | everyone | The artist's details, bio and albums in Cypher |
| `/albums/:id/edit` | staff | Edit an album's title, year and briefing, mark the briefing reviewed, or delete the album |
| `/tracks/:id` | everyone | The reading view: original and Russian translation side by side, phrase notes, breakdown panel, timeline. Users: Save, Still unclear. Staff: Translate, regenerate, edit and delete phrases and breakdowns |
| `/terms`, `/terms/:id` | everyone | The glossary with search, type/status filters, sorting and pages; a term's card with every track it comes up on |
| `/terms/:id/edit` | staff | Correct an AI term and mark it Reviewed |
| `/search` | staff | Search LRCLIB and import a song |
| `/review` | staff | Breakdowns readers marked as still unclear, most marks first |
| `/collections`, `/collections/:id` | users | Create, rename and delete collections; browse and remove saved tracks, terms and phrases |
| `/account` | users | Change username, email and password; delete the account |
| `/login`, `/signup` | guests | Forms. After login you return to the page you came from |

The EN/RU switch in the header changes the interface language and is remembered in the browser. The content (translations, notes, breakdowns, glossary) is Russian in both modes; the glossary's English text sits under "Read in English".

Search, filters, sort order, page and the open breakdown on a track (`?passage=`) all live in the URL query, so a reload or a shared link shows the same state.

| Path | Role |
|---|---|
| `src/api/` | All HTTP code: `client.ts` (fetch wrapper, token header, error shape), `resources.ts`, `auth.ts`, `collections.ts`, `lyrics.ts`, `types.ts` |
| `src/auth/` | `useAuth` (session state, token in `localStorage`), safe `next` redirects |
| `src/composables/` | `useAsync`, `useSubmit` (form state), `useQueryState` (URL query as state), `useElementWidth`, `useMediaQuery` |
| `src/reading/` | `grouping.ts` (merging overlapping phrases), `placement.ts` (finding phrases and passages in the lyrics even after LRCLIB shifts lines), `focus.ts` (the line a breakdown's text quotes), `generation.ts` (the generation notice and when to confirm), with Vitest tests |
| `src/i18n/` | vue-i18n setup and the English and Russian messages |
| `src/components/` | `reading/` (`ReadingSheet`, `PhrasePopup`, `PassagePanel`, `GenerationControls`), `TrackTimeline`, `TermDetail`, `SaveButton`, `LanguageSwitch`, `SearchSortBar`, `Pager`, form parts |
| `src/views/` | One component per route |

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173, proxies /api to localhost:8000
npm test           # Vitest unit tests
npm run build      # type-check with vue-tsc, then build to dist/
```

## Spotify extension (Spicetify)

`spicetify/` holds an extension for the Spotify desktop app, installed through [Spicetify](https://spicetify.app). While a track plays, it shows Cypher's explanations inside Spotify at the moment they come up.

- A Cypher button in the playbar is active when the current track has explained phrases or wordplay.
- When playback reaches a phrase, a card appears at the bottom right with the phrase, its Russian translation and note, and the glossary term if there is one.
- When playback reaches a passage with wordplay, the card shows the wordplay and a link that opens the full breakdown on the site. It appears at the line the wordplay quotes, or at the passage's first line if it quotes none.
- The button opens a panel with every phrase and wordplay on the track.

A Spotify track is matched to a Cypher track by artist name, album title and track number. The extension reads the API through nginx at `http://localhost:8080/api/`, which answers `/api/` with `Access-Control-Allow-Origin` for Spotify's origin only.

```bash
cd spicetify
npm install        # also downloads the Spicetify type definitions into src/types/
npm run deploy     # type-check, build dist/cypher.js, copy it into Spicetify, spicetify apply
```

Spicetify modifies the Spotify client, which Spotify's terms of use do not allow, so this is for personal use and demos.

## Repository layout

```
cypher/
├── docker-compose.yml        db, backend, worker, frontend
├── .env.example              configuration template (copy to .env)
├── docs/API.md               endpoint reference
├── postman/                  collection + environment
├── frontend/                 Vue app, Dockerfile, nginx.conf
├── spicetify/                Spotify extension
└── backend/
    ├── Dockerfile, entrypoint.sh, requirements.txt
    ├── config/               settings, URLs, pagination, permissions, error handler
    ├── catalog/              artists, albums, tracks, terms, seed
    ├── accounts/             signup, login, logout, profile, password
    ├── library/              collections, saved items, unclear marks
    └── annotations/          lyrics, LRCLIB client, import, translations, phrases,
                              passages, the two Gemini steps, generation jobs,
                              run_worker and export_seed commands
```

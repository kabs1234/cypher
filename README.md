# Cypher

A context layer for hip-hop listeners. Cypher explains the cultural context in hip-hop lyrics (people, places, events, brands, religious references, slang) for listeners who did not grow up inside that culture.

Open a track and its lyrics load with the lines that need context highlighted. Select one to read what it means, in English and in Russian, with sources. The explanations are written by AI (Google's Gemini, free tier) once per track and stored, so every later reader gets them straight from the database. Admins correct what the AI gets wrong and mark terms as reviewed.

Guests can read everything. Logged-in users can also:
- find any song on LRCLIB and import it
- generate its annotations
- keep private collections of tracks and terms

Built with Django + Django REST Framework + PostgreSQL, a Vue 3 + TypeScript frontend, a background worker for AI jobs, all in Docker Compose. There's also an optional Spotify extension.

This is a study project. Lyrics come from [LRCLIB](https://lrclib.net), an open lyrics database, at runtime. They are cached in the database and never committed to this repository.

## Data model

| Model | Main fields | Notes |
|---|---|---|
| `Artist` | name, city_region, active_since, bio | |
| `Album` | title, release_year, artist → Artist, overview, overview_status | Songs imported without an album go under "Singles" |
| `Track` | title, album → Album, track_number, duration_seconds, lrclib_id, annotation_status | `annotation_status`: none / queued / running / done / failed |
| `Lyrics` | track ↔ Track (one-to-one), synced_lrc, plain_text, is_instrumental | Fetched from LRCLIB on first view |
| `Term` | name, type, explanation, explanation_ru, sources, status, notes | type: slang / person / place / event / brand / religion / other; status: ai_generated / reviewed |
| `TrackReference` | track → Track, term → Term, timestamp_seconds, line_index, quote, context_note | Links a term to one lyric line; `quote` is the phrase being explained |
| `GenerationJob` | track → Track, requested_by → User, status, error, timestamps | The worker's queue; one active job per track |
| `Collection` | owner → User, name, description, is_default | Every user gets a "Favorites" collection at signup |
| `CollectionItem` | collection → Collection, track → Track **or** term → Term | Exactly one of track/term; no duplicates |
| `User`, `Token` | Django's user and DRF's auth token | |

## How annotation works

1. A logged-in user opens a track (seeded, or imported from LRCLIB) and presses **Generate annotations**. The API answers `202` and queues a `GenerationJob`.
2. The `worker` service picks the job up. It sends Gemini the numbered lyric lines and the names of terms already in the database. Gemini answers in a fixed JSON shape: for each line that needs context, the quote, the term, its type, an English and a Russian explanation, sources, and a one-line note.
3. Every item is validated before saving:
   - the line exists
   - the quote really appears in that line
   - the type is valid
   - at least one source URL actually opens (the backend requests each one; dead links are removed)

   Invalid items are dropped. Terms are reused by name, and a term an admin has reviewed is never overwritten.
4. The track page checks every 3 seconds until the job is done, then shows the highlights. Everyone after that reads them from the database.

Without `GEMINI_API_KEY`, generate answers `503 AI generation isn't configured`. Everything else works, including the seeded album, which ships with its annotations.

The free Gemini tier is enough for this: one track is one request. Grounding with Google Search isn't included in the free tier (it answers 429), so Gemini writes from its own knowledge and the source check above catches made-up links. Free daily limits are small and differ per model and project (check yours in AI Studio). When the quota runs out, the job fails with "Gemini's free quota is used up for now" and can be retried the next day.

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

On the first start the backend applies migrations and seeds Kendrick Lamar's *DAMN.* (14 tracks with their LRCLIB ids, 22 terms, 28 references).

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
| `GEMINI_MODEL` | backend, worker | `gemini-3.8-flash` | Which Gemini model annotates. Defaults to `gemini-3.8-flash`; switch to `gemini-3.5-flash-lite` if your free daily quota for Flash runs out |

## API, Swagger and Postman

The full endpoint reference is in [docs/API.md](docs/API.md). The API authenticates with DRF tokens: send `Authorization: Token <key>`, where the key comes from signup or login. Lists are paginated (`?page=`, `?page_size=` up to 100) and take `?search=` and `?ordering=`. Every error has the shape `{"detail": "...", "errors": {field: [...]}}`.

`postman/` holds the collection (59 requests in 7 folders) and the **Cypher Local** environment (`base_url = http://localhost:8080`). The run:
1. signs up a fresh user and keeps its token
2. walks through the catalog, staff-only edits, lyrics and import, collections and error cases
3. deletes what it created, including that user

Staff-only requests need a superuser: create one, then put its credentials in the environment's `admin_username` / `admin_password`. Without them those 10 requests are skipped, so a plain run still passes (49 requests).

```bash
npx newman run postman/cypher.postman_collection.json -e postman/cypher.postman_environment.json
```

## Seed data

Seed files live in `backend/catalog/seed_data/`, one JSON file per album, with each track's LRCLIB id but no lyrics. `python manage.py seed` loads them only when the database is empty. Seeded tracks start as `done`, and their references are snapped to the nearest lyric line when the lyrics first load.

## Frontend

The Vue app in `frontend/`.

| Route | Who | What |
|---|---|---|
| `/` | everyone | Albums, with search, sorting and pages |
| `/albums/:id` | everyone | Album briefing and its tracks with annotation state |
| `/artists/:id` | everyone | The artist's details, bio and albums in Cypher |
| `/albums/:id/edit` | staff | Edit an album's title, year and briefing, mark the briefing reviewed, or delete the album |
| `/tracks/:id` | everyone | Lyrics with highlighted phrases, timeline, the selected term's explanation. Users: Save and Generate. Staff: edit term, delete annotation, regenerate |
| `/terms`, `/terms/:id` | everyone | Terms with search, type/status filters, sorting and pages; term detail with every track it appears on |
| `/terms/:id/edit` | staff | Correct an AI term and mark it Reviewed |
| `/search` | users | Search LRCLIB and import a song |
| `/collections`, `/collections/:id` | users | Create, rename and delete collections; browse and remove saved tracks and terms |
| `/account` | users | Change username, email and password; delete the account |
| `/login`, `/signup` | guests | Forms. After login you return to the page you came from |

Search, filters, sort order, page and the selected moment on a track all live in the URL query, so a reload or a shared link shows the same state.

| Path | Role |
|---|---|
| `src/api/` | All HTTP code: `client.ts` (fetch wrapper, token header, error shape), `resources.ts`, `auth.ts`, `collections.ts`, `lyrics.ts`, `types.ts` |
| `src/auth/` | `useAuth` (session state, token in `localStorage`), safe `next` redirects |
| `src/composables/` | `useAsync`, `useSubmit` (form state), `useQueryState` (URL query as state), `useElementWidth` |
| `src/components/` | `LyricSheet`, `TrackTimeline`, `TermDetail`, `SaveButton`, `SearchSortBar`, `Pager`, form parts |
| `src/views/` | One component per route |

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173, proxies /api to localhost:8000
npm run build      # type-check with vue-tsc, then build to dist/
```

## Spotify extension (Spicetify)

`spicetify/` holds an extension for the Spotify desktop app, installed through [Spicetify](https://spicetify.app). While a track plays, it shows Cypher's explanations inside Spotify at the moment they come up.

- A Cypher button in the playbar is active when the current track has references.
- When playback reaches a reference, a card appears at the bottom right with the terms and the note.
- The button opens a panel with every reference on the track.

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
    ├── catalog/              artists, albums, tracks, terms, references, seed
    ├── accounts/             signup, login, logout, profile, password
    ├── library/              collections and saved items
    └── annotations/          lyrics, LRCLIB client, import, Gemini generator,
                              generation jobs, run_worker command
```

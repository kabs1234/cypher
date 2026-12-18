# Cypher API reference

Base URL: `http://localhost:8080/api` through nginx, or `http://localhost:8000/api` straight to the backend. Interactive docs: `/api/docs/` (Swagger UI); schema: `/api/schema/`.

## Authentication

Token authentication. Sign up or log in to get a token, then send it on every request:

```
Authorization: Token 9944b09199c62bcf9418ad846dd0e4bbdfc6ee4b
```

There are three kinds of caller:

| Caller | Can |
|---|---|
| Guest | Read albums, tracks, lyrics, translations, phrases, passages and terms |
| User | Everything a guest can, plus save tracks, terms and phrases to own collections, mark passages as still unclear, and manage the account |
| Staff (`is_staff`, made with `createsuperuser`) | Everything a user can, plus import songs, search LRCLIB, start AI generation, and edit catalog data, translations, phrases and passages |

A token that is no longer valid (after logout, password change or account deletion) gets `401` on every request, public ones included. Drop it and retry as a guest.

## Conventions

- **Pagination**: every list returns `{"count", "next", "previous", "results"}`. Use `?page=` (from 1) and `?page_size=` (default 20, max 100).
- **Search and sort**: `?search=` matches the fields listed per resource; `?ordering=field` or `?ordering=-field` for descending.
- **Errors**: every error body is `{"detail": "..."}`. Validation errors add `"errors": {field: [messages]}`, and errors that don't belong to one field go under `non_field_errors`:

```json
{"detail": "Invalid input.", "errors": {"password": ["This password is too common."]}}
```

## Status codes

| Code | When |
|---|---|
| 200 | Read or update succeeded; import of a song that was already imported |
| 201 | Created (signup, import of a new song, collection, item, staff catalog writes) |
| 202 | Generation job queued |
| 204 | Deleted, or logged out |
| 400 | Validation failed, unknown filter value, duplicate item, deleting the Favorites collection |
| 401 | No token, or the token is invalid, on an endpoint that needs one |
| 403 | Logged in but not staff, on a staff-only write |
| 404 | Not found, including another user's collection |
| 409 | Generation already queued or running for the track |
| 422 | The track has no lyrics to translate or explain (instrumental or empty) |
| 502 | LRCLIB could not be reached |
| 503 | AI generation isn't configured (`GEMINI_API_KEY` is empty) |

## Endpoints at a glance

| Method | Path | Who | What |
|---|---|---|---|
| POST | `/auth/signup/` | guest | Create an account, get a token |
| POST | `/auth/login/` | guest | Get a token |
| POST | `/auth/logout/` | user | Delete the current token |
| GET, PATCH | `/auth/me/` | user | Read or change username and email |
| DELETE | `/auth/me/` | user | Delete the account (needs the password) |
| POST | `/auth/password/` | user | Change password, get a new token |
| GET | `/artists/`, `/artists/{id}/` | anyone | List, read |
| POST, PUT, PATCH, DELETE | `/artists/…` | staff | Write |
| GET | `/albums/`, `/albums/{id}/` | anyone | List, read |
| POST, PUT, PATCH, DELETE | `/albums/…` | staff | Write |
| GET | `/tracks/`, `/tracks/{id}/` | anyone | List, read |
| POST, PUT, PATCH, DELETE | `/tracks/…` | staff | Write |
| GET | `/tracks/{id}/lyrics/` | anyone | Lyric lines (fetched from LRCLIB once) |
| POST | `/tracks/{id}/generate/` | staff | Queue AI translation, breakdowns or both |
| GET | `/tracks/{id}/regeneration-impact/?step=` | staff | What a regeneration would delete |
| POST | `/tracks/import/` | staff | Import a song from LRCLIB |
| GET | `/lrclib/search/?q=` | staff | Search LRCLIB |
| GET | `/terms/`, `/terms/{id}/` | anyone | List, read |
| POST, PUT, PATCH, DELETE | `/terms/…` | staff | Write (e.g. mark reviewed) |
| GET | `/line-translations/`, `/line-translations/{id}/` | anyone | List, read |
| PATCH, DELETE | `/line-translations/{id}/` | staff | Correct or remove |
| GET | `/phrases/`, `/phrases/{id}/` | anyone | List, read |
| PATCH, DELETE | `/phrases/{id}/` | staff | Correct or remove |
| GET | `/passages/`, `/passages/{id}/` | anyone | List, read |
| PATCH, DELETE | `/passages/{id}/` | staff | Correct or remove |
| PUT, DELETE | `/passages/{id}/unclear/` | user | Mark or unmark "still unclear" |
| GET | `/passages/needs-review/` | staff | Passages readers marked unclear, most marks first |
| GET, POST | `/collections/` | user | Own collections |
| GET, PATCH, PUT, DELETE | `/collections/{id}/` | owner | One collection |
| GET, POST | `/collections/{id}/items/` | owner | Saved items |
| DELETE | `/collections/{id}/items/{item_id}/` | owner | Remove an item |
| GET | `/saved/?track=`, `?term=` or `?phrase=` | user | Which own collections hold this item |

## Auth: `/api/auth/`

**Sign up**: `POST /auth/signup/`

```json
{"username": "ann", "email": "ann@example.com", "password": "listen-to-damn-2017"}
```

`email` is optional. The password goes through Django's validators (length, common passwords, numeric only, too similar to the username). Answers `201`:

```json
{"token": "9944b0…", "user": {"id": 3, "username": "ann", "email": "ann@example.com", "is_staff": false, "date_joined": "2026-12-18T18:44:43Z"}}
```

The new user automatically gets a collection named "Favorites".

**Log in**: `POST /auth/login/` `{"username", "password"}` → `200` with the same shape. Wrong credentials → `400` with `"Wrong username or password."`.

**Log out**: `POST /auth/logout/` → `204`. The token stops working.

**Me**: `GET /auth/me/` → the user. `PATCH /auth/me/` `{"username"?, "email"?}` → the updated user. `DELETE /auth/me/` with `{"password"}` → `204`; a wrong password → `400` on `password`.

**Change password**: `POST /auth/password/` `{"current_password", "new_password"}` → `200 {"token": "<new>"}`. All old tokens stop working. A wrong current password → `400` on `current_password`.

## Artists: `/api/artists/`

Fields: `id`, `name` (unique), `city_region`, `active_since` (nullable), `bio`, `created_at`, `updated_at`.
Search: `name`. Ordering: `name`, `active_since`.

## Albums: `/api/albums/`

Fields: `id`, `title`, `release_year` (nullable), `artist` (id), `artist_name` (read-only), `overview`, `overview_status` (`ai_generated` / `reviewed`), timestamps. `(artist, title)` is unique.
Filter: `artist`. Search: `title`, artist name. Ordering: `title`, `release_year`, `created_at`.

```
GET /api/albums/?search=damn&ordering=-release_year&page=1
```

## Tracks: `/api/tracks/`

Fields: `id`, `title`, `album`, `album_title`, `artist`, `artist_name`, `track_number` (nullable for singles), `duration_seconds`, and these read-only fields:
- `lrclib_id`
- `translation_status` and `breakdown_status`, each `none` / `queued` / `running` / `done` / `failed`
- `generation_error` (the last job's error when either status is `failed`)
- `passage_count`

Filters: `album`, `artist`, `translation_status`, `breakdown_status`. Search: title, album title, artist name. Ordering: `title`, `created_at`, `duration_seconds`, `track_number`.

```
GET /api/tracks/?album=1&ordering=track_number
GET /api/tracks/?search=kendrick&breakdown_status=done
```

**Lyrics**: `GET /api/tracks/{id}/lyrics/` (anyone). On the first call the backend fetches the lyrics from LRCLIB (by `lrclib_id`, or by artist, title, album and duration) and stores them. Later calls read the database.

```json
{
  "is_instrumental": false,
  "has_synced": true,
  "lines": [
    {"index": 0, "seconds": 12.4, "text": "…"},
    {"index": 1, "seconds": 15.9, "text": "…"}
  ]
}
```

`seconds` is `null` when LRCLIB has only plain lyrics. `404` when LRCLIB has nothing; `502` when it can't be reached.

**Generate**: `POST /api/tracks/{id}/generate/` (staff) with `{"step": "full"}`, `"translation"` or `"breakdown"`. The body is optional and `full` is the default: it runs the translation, then the breakdowns. Answers `202` with the job: `{"id", "step", "status": "queued", "track", "error", "created_at", "started_at", "finished_at"}`. The matching status fields move `queued` → `running` → `done` or `failed`; poll `GET /api/tracks/{id}/` to follow them.

A step replaces only what it produces. `translation` replaces the line translations and the phrases it made; `breakdown` replaces the passages and the phrases it made. Saved phrases and unclear marks on what is replaced are deleted with it.

It answers with an error in these cases:
- `403`: the caller isn't staff
- `409`: a job for the track is already queued or running
- `422`: the track has no lyrics
- `503`: no API key is configured

**Regeneration impact**: `GET /api/tracks/{id}/regeneration-impact/?step=breakdown` (staff) → `{"saved_phrases": 3, "unclear_marks": 1}`, what running that step would delete. The site asks for confirmation with these numbers.

**Import**: `POST /api/tracks/import/` `{"lrclib_id": 567910}` (staff). It creates the artist, the album ("Singles" when LRCLIB has none) and the track, and stores the lyrics. Answers `201` with the track, or `200` with the existing track if that LRCLIB id was already imported. An unknown id → `404`.

## LRCLIB search: `/api/lrclib/search/?q=`

Staff only. `q` is required (`400` without it). Returns up to 20 results, unpaginated:

```json
[
  {"lrclib_id": 567910, "track": "DNA.", "artist": "Kendrick Lamar", "album": "DAMN.", "duration_seconds": 185, "has_synced": true, "already_imported_track_id": 2}
]
```

## Terms: `/api/terms/`

Fields: `id`, `name` (unique), `type`, `explanation`, `explanation_ru`, `sources` (one URL per line), `status` (`ai_generated` / `reviewed`), `notes`, timestamps.
Filters: `type`, `status` (an unknown value → `400`). Search: name, explanation. Ordering: `name`, `created_at`.

Terms are created by the AI. Staff correct them and mark them reviewed:

```
PATCH /api/terms/16/   {"status": "reviewed"}
```

## Line translations: `/api/line-translations/`

One Russian translation per lyric line. Fields: `id`, `track`, `line_index`, `text`. Filter: `track`. Ordering: `line_index`. Staff can `PATCH {"text"}` or delete one. Readers can't create them: only the AI pipeline, started by staff, writes translations.

```
GET /api/line-translations/?track=2&page_size=100
```

## Phrases: `/api/phrases/`

A phrase is a fragment of one lyric line with a short Russian note, and optionally a link to a glossary term.

Fields:
- `id`, `track`, `track_title`, `line_index`, `seconds`
- `original`: the fragment as it appears in the line
- `translated`: the matching words in that line's Russian translation (may be empty)
- `note`: up to 300 characters, in Russian
- `term` and `term_detail` (nullable)
- `origin`: `translation` or `breakdown`, the step that wrote it
- timestamps

A phrase needs a `note` or a `term`. Filters: `track`, `term`. Ordering: `line_index`, `seconds`. Staff can `PATCH` `translated`, `note` and `term`.

```
GET /api/phrases/?term=16
PATCH /api/phrases/41/   {"note": "toaster — сленговое название пистолета"}
```

## Passages: `/api/passages/`

A passage explains a run of lines: the wordplay in it, what it means and what is between the lines.

Fields:
- `id`, `track`, `first_line`, `last_line` (0-based, inclusive), `seconds`
- `first_line_text`: the opening of the first line, up to 40 characters, used to find the passage again if the lyrics shift
- `wordplay`, `meaning`, `interpretation` (Russian; `meaning` is required)
- `is_unclear`: whether the caller marked it (always `false` for guests)
- `unclear_count`: how many readers marked it; `null` unless the caller is staff
- timestamps

Passages of one track can't overlap, and `first_line` can't come after `last_line` (`400`). Filter: `track`. Ordering: `first_line`, `seconds`.

Staff edit with `PATCH` (a full `PUT` answers `405`). Changing `first_line` or `last_line` recomputes `seconds` and `first_line_text` and clears the passage's unclear marks, since they were about different lines.

**Still unclear**: `PUT /api/passages/{id}/unclear/` marks the passage for the caller and `DELETE` unmarks it (user, `204` both, and repeating either is harmless).

**Needs review**: `GET /api/passages/needs-review/` (staff) lists passages with at least one mark, most marks first, each with `track_title` and `album_title` added.

## Collections: `/api/collections/`

Only the caller's own collections. Anyone else's answer `404`.

Fields: `id`, `name` (unique per user, up to 80), `description`, `is_default` (read-only), `item_count` (read-only), timestamps.
Search: `name`. Ordering: `name`, `created_at`.

- `POST /collections/` `{"name", "description"?}` → `201`.
- `PATCH /collections/{id}/` renames or redescribes it.
- `DELETE /collections/{id}/` → `204`, or `400` for the default "Favorites" collection.

**Items**: `/api/collections/{id}/items/`

- `GET` lists items (newest first, paginated). Each item is `{"id", "track", "term", "phrase", "added_at", "track_detail", "term_detail", "phrase_detail"}`, and exactly one of track/term/phrase is set. `phrase_detail` is `{"id", "track", "track_title", "original", "translated", "note", "term_detail"}`. Filter with `?kind=track`, `?kind=term` or `?kind=phrase`.
- `POST` with `{"track": 2}`, `{"term": 16}` or `{"phrase": 41}` → `201`. More than one or none → `400`. Saving the same item twice → `400`.
- `DELETE /collections/{id}/items/{item_id}/` → `204`.

**Saved lookup**: `GET /api/saved/?track=2` (or `?term=16`, `?phrase=41`) → `[{"collection": 4, "item": 9}]`, the caller's collections that already hold the item. The frontend uses it to show the Save button's state.

# Data contract for hand-offs

*Hanif — Objective 1, PI2.* One set of rules for every file that moves between
components. The same rules are enforced in code by
[`src/timbrelio/integration/contract.py`](../../src/timbrelio/integration/contract.py).

## General rules

1. **Format.** UTF-8 CSV with a header row; run metadata as JSON. No Excel files, no pickles.
2. **Track IDs are text.** Always the six-digit FMA ID with leading zeros (`000002`, never `2`).
   Read every ID column with `dtype=str` (`track_id`, `seed_track_id`, `neighbour_track_id`).
3. **One key.** `track_id` is the only join key. Never join on row order or title.
4. **Audio paths are relative POSIX paths** beneath the audio root: `000/000002.mp3`.
   No drive letters, no backslashes, no leading `/`, no `..`, no `fma_small/` prefix.
5. **No audio or participant data in Git.** Generated artifacts go under `artifacts/`
   (already in `.gitignore`).
6. **Never overwrite.** Each step writes a new folder or file and refuses an existing one.
7. **Provenance.** Each run records its seed, configuration, package versions and the
   SHA-256 of its inputs.

## Artifacts

### `conventional.csv` / `openl3.csv` — feature tables

| Column | Type | Rule |
|---|---|---|
| `track_id` | text | six-digit FMA ID, unique |
| `title`, `genre` | text | optional; ignored as features |
| every other column | float | finite; conventional = 91 columns, OpenL3 = 512 columns |

Both tables must contain the **same set of track IDs** before evaluation; a clip that
fails in either representation is excluded from both and logged.

### `manifest.csv` — track metadata and audio locations

| Column | Type | Rule |
|---|---|---|
| `track_id` | text | unique, six-digit |
| `title`, `artist`, `album` | text | from FMA metadata |
| `genre` | text | official FMA `track.genre_top` (one of the eight FMA Small genres); blank until joined |
| `genre_tags` | text | Nick's genre tags joined with `\|`; display only, never an evaluation label |
| `audio_path` | text | relative POSIX path, rule 4 |
| `audio_status` | text | `unverified`, `available` or `missing` |

### `coordinates.csv` — maps for the browser

| Column | Type | Rule |
|---|---|---|
| `track_id` | text | unique within each (`representation`, `projection`) |
| `representation` | text | `Conventional` or `OpenL3` |
| `projection` | text | `PCA`, `UMAP` or `SOM` (SOM: best-matching unit of a 20×20 map, seeded offset inside the unit) |
| `x`, `y` | float | finite |
| `cluster` | integer | `-1` = HDBSCAN noise; whole numbers only |
| `title`, `artist`, `genre`, `audio_path`, `audio_status` | text | copied from the manifest by `track_id` |

Every (`representation`, `projection`) map must cover **the same track IDs**.

### `neighbours.csv` — original-space retrieval results

| Column | Type | Rule |
|---|---|---|
| `seed_track_id` | text | every mapped track appears as a seed |
| `representation` | text | matches a representation in `coordinates.csv` |
| `neighbour_track_id` | text | on the same map; never equal to the seed |
| `rank` | integer | 1–5, unique per seed |
| `distance` | float | cosine distance in standardized original feature space (0–2) |

Neighbours are **never** computed from 2-D map coordinates.

### `run.json` / `configuration.json` — provenance

Seed, method settings, projections produced, track count, IDs excluded during alignment,
input file names with SHA-256, and Python/package versions.

## Starting the browser on a bundle

```powershell
$env:TIMBRELIO_COORDINATES_PATH = "artifacts\integration\bundle\coordinates.csv"
$env:TIMBRELIO_NEIGHBOURS_PATH  = "artifacts\integration\bundle\neighbours.csv"
$env:TIMBRELIO_AUDIO_ROOT       = "C:\path\to\fma_small"
streamlit run app.py
```

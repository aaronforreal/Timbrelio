# Observed pilot session form

Use an anonymous session ID. Follow the stopping and scoring rules in README.md.
Keep actual records separate from the practice examples in `sessions/`.

- Session ID and date:
- Exact app commit SHA or archived build link:
- Coordinate artifact path, checksum, configuration:
- Neighbour artifact paths, checksums, configuration:
- Audio manifest/root, file identifiers, checksums:
- Browser and viewport:
- Voluntary participation confirmed:
- Preflight passed (filters/reset, playable seed and two neighbours, Locate, PCA/UMAP):

For each task, record:

- Task number and clean starting state confirmed:
- Outcome (`completed`, `incomplete`, `technically blocked`):
- Elapsed seconds (maximum 180):
- Stopping reason (all checks passed, gave up/asked to stop, time limit, technical failure):
- Completion checks passed/missing:
- Major errors / minor errors:
- Assistance count and prompts:
- Issue codes and technical failures:
- Observable end state, participant comment, factual observer note:

Task 1 additional observations, before Reset filters:

- Active genre filter:
- Colour points by setting (must be Genre):
- Selected track ID, displayed title, participant's reported title or ID:
- Full map restored by Reset filters:

Task 2 additional observations:

- Original preflighted seed ID/title:
- Playback order with IDs and ranks (seed, then first two enabled neighbours):
- Located neighbour ID:
- Participant's exact answer to which track remains selected:
- Actual selected ID shown after Locate:
- Answer correctly identifies original seed (yes/no):
- Unavailable clips and effect on completion:

Task 3 additional observations:

- Selected ID in PCA and centre/edge description:
- UMAP selected ID or explicit unavailable-track notice:
- Participant's visible structural comparison:
- Returned to PCA:

Aggregate by task: attempted, completed, incomplete, technically blocked,
completed-time count and median (N/A if none), assisted completions, errors,
and assistance totals. Keep incomplete/blocked elapsed times out of the median.

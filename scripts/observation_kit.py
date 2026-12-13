"""Create a local listening page and anonymous task sheets for a paired FMA run."""
import argparse
import csv
import html
import json
import tempfile
from pathlib import Path

import pandas as pd

from timbrelio.handoff import read_manifest
from timbrelio.project import EVIDENCE_COLUMNS
from timbrelio.report import ranked_neighbours


def create(run, audio_root, output):
    project = json.loads((run / "evaluation/project.json").read_text())
    primary = run / "evaluation" / f"seed-{project['seeds'][0]}"
    manifest = read_manifest(run / "prepared/manifest.csv")
    root = audio_root.resolve(strict=True)

    def player(track):
        path = (root / manifest.at[track, "audio_path"]).resolve(strict=True)
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError(f"Invalid audio path for {track}")
        return f'<audio controls preload="none" src="{html.escape(path.as_uri())}"></audio>'

    page = ['''<!doctype html><html lang="en"><meta charset="utf-8">
<title>Timbrelio listening session</title>
<style>body{font:17px/1.55 system-ui;max-width:820px;margin:3rem auto;padding:1rem;color:#202233}
section{border-top:1px solid #aaa;padding:1rem 0}audio{max-width:100%;vertical-align:middle}
label{display:block;margin:1rem 0}button,select,input{font:inherit;padding:.4rem}
input{width:92%}button{background:#34326b;color:white;border:0;border-radius:.5rem}</style>
<h1>Listening session</h1><p>Compare each seed with its five neighbours. Mark useful or
misleading matches only after listening. Describe what you heard in the rhythm,
instruments or timbre. Leave unassessed rows blank. Download before closing.</p>''']
    for name in ("Conventional", "OpenL3"):
        folder = primary / name
        candidates = pd.read_csv(folder / "listening_candidates.csv", dtype=str)
        ranked = ranked_neighbours(folder, name, manifest.index)
        for seed in candidates.seed_track_id.unique():
            rows = ranked.loc[ranked.seed_track_id == seed].sort_values("rank")
            if len(rows) != 5:
                raise ValueError(f"Missing neighbours for {seed}")
            page.append(f'<section><h2>{name} · Seed {html.escape(seed)}</h2>{player(seed)}')
            for row in rows.itertuples():
                track = row.neighbour_track_id
                page.append(f'''<div data-name="{name}" data-seed="{html.escape(seed)}"
data-track="{html.escape(track)}"><label>Rank {row.rank} · {html.escape(track)} {player(track)}
<select aria-label="Assessment"><option value="">Unassessed</option>
<option>useful</option><option>misleading</option></select></label>
<input aria-label="Listening notes" placeholder="What do you hear?"></div>''')
            page.append("</section>")
    page.append(r'''<button onclick="save()">Download listening.csv</button>
<script>
function save() {
  const rows = ["representation,seed_track_id,neighbour_track_id,assessment,observation"];
  for (const pair of document.querySelectorAll("[data-seed]")) {
    const {name,seed,track} = pair.dataset;
    const rating = pair.querySelector("select").value;
    const note = pair.querySelector("input").value.trim();
    if (!rating && !note) continue;
    if (!rating || !note) { alert("Complete the assessment and notes for " + track); return; }
    rows.push([name,seed,track,rating,note].map(s => '"' + s.replaceAll('"','""') + '"').join(","));
  }
  if (rows.length === 1) { alert("No observations yet."); return; }
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([rows.join("\r\n") + "\r\n"], {type:"text/csv"}));
  link.download = "listening.csv";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
</script></html>''')
    (output / "listen.html").write_text("\n".join(page), encoding="utf-8")
    with (output / "sessions.csv").open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(EVIDENCE_COLUMNS["sessions.csv"])
        for number in range(1, 7):
            for task in ("filter", "listen", "projection"):
                writer.writerow([f"P{number:02d}", task, "", "", "", ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("run", "audio_root", "output"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Use a new directory to preserve existing observations")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as tmp:
        staged = Path(tmp) / "kit"
        staged.mkdir()
        create(args.run, args.audio_root, staged)
        staged.rename(args.output)

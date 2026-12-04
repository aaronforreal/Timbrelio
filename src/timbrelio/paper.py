"""Build an ISMIR evaluation paper from paired studies and observed evidence."""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import median

import pandas as pd

from timbrelio.report import format_metric, result_tables, load_run, ranked_neighbours
from timbrelio.usability import summarize


def tex(value):
    escape = {"\\": r"\textbackslash{}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
    escape.update({c: "\\" + c for c in "&%$#_{}"})
    return "".join(escape.get(c, c) for c in str(value))


def records(path):
    with path.open(newline="", encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def required(row, field):
    value = row[field].strip()
    if not value:
        raise ValueError(f"Missing {field}")
    return value


def paper(conventional, openl3, evidence):
    sections = [r"\documentclass{article}", r"\usepackage[T1]{fontenc}", r"\usepackage{ismir}",
                r"\usepackage{graphicx,url,color}",
                r"\title{Evaluating Timbrelio for Content-Based Music Browsing}",
                r"\oneauthor{Timbrelio project team}{University of Victoria}",
                r"\def\authorname{Timbrelio project team}",
                r"\begin{document}", r"\maketitle", r"\begin{abstract}",
                "We evaluate music retrieval, projection, clustering, and browsing on aligned "
                "Conventional and OpenL3 features. Listening observations and timed browsing "
                "tasks complement comparison against top-level genre labels.", r"\end{abstract}",
                r"\section{Methods}", "We rank five neighbours by cosine distance on standardized features. "
                "We measure map trustworthiness and neighbour overlap, and compare k-means and HDBSCAN "
                "in standardized feature space. Silhouette excludes noise. Adjusted Rand index "
                "includes noise and excludes tracks without reference labels.",
                r"\section{Paired results}", result_tables(conventional, openl3),
                r"\section{Sensitivity and configuration}"]
    learned_summary, _, _ = load_run(openl3, "OpenL3")
    learned = learned_summary.get("representation_metadata")
    if learned is not None:
        config, model = learned["config"], learned["model"]
        description = (
            f"Learned features use OpenL3 {model['versions']['openl3']} with {config['content_type']} weights, "
            f"{config['input_repr']} input, {config['embedding_size']} dimensions, and the {model['frontend']} frontend. "
            f"We convert excerpts to mono at {model['sample_rate']} Hz and use at most {config['duration']} seconds. "
            f"The window hop is {config['hop_size']} seconds. Aggregation: {model['aggregation']}. "
            f"Weights SHA-256: {model['weights_sha256']}. "
            f"Extraction retained {learned['successful_tracks']} of {learned['requested_tracks']} requested tracks; "
            "both representations use the same retained cohort. Excluded audio is logged separately."
        )
        sections.insert(sections.index(r"\section{Paired results}"), tex(description))
    choices = records(evidence / "choices.csv")
    listening = records(evidence / "listening.csv")
    names = {"Conventional": conventional, "OpenL3": openl3}
    if {r["representation"] for r in choices} != set(names) or len(choices) != 2:
        raise ValueError("Provide one measured configuration decision for each representation")
    seen = set()
    for choice in choices:
        name = choice["representation"]
        folder = names[name]
        study = json.loads((folder / "study.json").read_text())
        sections.append(r"\subsection{" + tex(name) + "}")
        for method, group, columns in [
            ("umap", "projection", ["trustworthiness", "neighbor_overlap", "runtime_seconds"]),
            ("hdbscan", "cluster", ["silhouette", "adjusted_rand_index", "noise_rate", "runtime_seconds"]),
        ]:
            metrics = pd.read_csv(folder / f"{group}_metrics.csv")
            metrics = metrics.loc[metrics.method == method].set_index("run", verify_integrity=True)
            prefix = "umap-" if method == "umap" else "hdb-"
            variants = [key for key in study["configurations"] if key == "baseline" or key.startswith(prefix)]
            selected = required(choice, method + "_run")
            if selected not in variants:
                raise ValueError(f"Unknown {method} choice: {selected}")
            for variant in variants:
                row = metrics.loc[variant]
                values = ", ".join(tex(c.replace("_", " ")) + " " + format_metric(row[c]) for c in columns)
                sections.append(f"{method.upper()} ({tex(variant)}): {values}.\n")
            sections.append(f"Selected {method.upper()} run: {tex(selected)}. "
                            + tex(required(choice, method + "_reason")) + "\n")
        _, labels, _ = load_run(folder, name)
        neighbours = ranked_neighbours(folder, name, labels.index)
        for obs in [r for r in listening if r["representation"] == name]:
            seed, track, kind = obs["seed_track_id"], obs["neighbour_track_id"], obs["assessment"]
            match = neighbours[(neighbours.seed_track_id == seed) & (neighbours.neighbour_track_id == track)]
            key = (name, seed, track)
            if len(match) != 1 or key in seen or kind not in {"useful", "misleading"}:
                raise ValueError("Listening evidence needs a unique saved neighbour and a valid assessment")
            seen.add(key)
            sections.append(f"Listening example ({tex(kind)}): seed {tex(seed)}, rank "
                            f"{tex(match.iloc[0]['rank'])}, track {tex(track)}. "
                            + tex(required(obs, "observation")) + "\n")
    if len(seen) != len(listening) or {r["assessment"] for r in listening} != {"useful", "misleading"}:
        raise ValueError("Supply observed useful and misleading examples from the named runs")
    sections.append(r"\section{Browser study}")
    sessions = records(evidence / "sessions.csv")
    for task, attempts, completed, seconds in summarize(sessions):
        sections.append(f"For {tex(task)}, {completed} of {attempts} participants completed the task. "
                        f"Median completed time (seconds): {format_metric(seconds)}.\n")
        comments = {}
        assisted = 0
        for row in sessions:
            if not row.get("assistance", "").strip():
                raise ValueError("Record assistance for every task; use 'none' when unassisted")
            if row["task"].strip() == task and row["assistance"].strip().casefold() not in {"none", "no", "0"}:
                assisted += 1
            if row["task"].strip() == task and row["comment"].strip():
                comments.setdefault(row["comment"].strip(), set()).add(row["participant"].strip())
        sections.append(f"{assisted} of {attempts} attempts required assistance.\n")
        for comment, people in comments.items():
            sections.append(f"{len(people)} participant(s): {tex(comment)}\n")
    timings = records(evidence / "timings.csv")
    expected = {"extraction", "startup", "filter", "selection"}
    if {r["operation"] for r in timings} != expected:
        raise ValueError("Supply extraction, startup, filter and selection timings")
    groups = {}
    for row in timings:
        seconds = float(row["seconds"])
        if (not math.isfinite(seconds) or seconds < 0 or int(row["track_count"]) < 1
                or not row["track_count"].strip().isdigit()):
            raise ValueError("Invalid timing or track count")
        key = tuple(required(row, c) for c in ("operation", "build", "machine", "track_count", "state"))
        groups.setdefault(key, []).append(seconds)
    sections.append(r"\section{Performance}")
    for (op, build, machine, count, state), times in groups.items():
        sections.append(f"{tex(op)} on {tex(machine)}, build {tex(build)}, {tex(count)} tracks "
                        f"({tex(state)}): median {median(times):.3f} seconds across {len(times)} measurement(s).\n")
    sections += [r"\section{Limitations}", "Genre is a coarse proxy for perceived similarity. "
                 "Projection can distort distances, and excluding unlabelled neighbours can change the "
                 "evaluated seed population. Timings depend on hardware and cache state. A small "
                 "convenience sample limits generalization of the browsing observations.", r"\end{document}"]
    return "\n".join(sections) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("conventional", "openl3", "evidence", "output"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    content = paper(args.conventional, args.openl3, args.evidence)
    with args.output.open("x") as target:
        target.write(content)


if __name__ == "__main__":
    main()

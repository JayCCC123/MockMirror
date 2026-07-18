#!/usr/bin/env python3
"""Calibration CLI — issues #2 (dataset coverage) and #3 (agreement report).

Usage, from apps/api with the venv active:

    # 1. check the dataset spans roles/tiers before spending LLM calls on it
    python scripts/run_calibration.py check --dataset tests/fixtures/calibration

    # 2. score every clip with the configured judge, cache the raw output
    python scripts/run_calibration.py score --dataset <dir> --out build/llm_scores.json

    # 3. merge in the humans' CSV and write the correlation report
    python scripts/run_calibration.py report --dataset <dir> \
        --llm-scores build/llm_scores.json \
        --human-scores <dir>/human_scores.csv \
        --out docs/calibration-report.md

`score` and `report` are separate on purpose: scoring costs real LLM calls, and
you'll regenerate the report many times while the raters trickle in.
"""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

# Allow running as a plain script from apps/api without installing the package.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.calibration.agreement import (  # noqa: E402
    compute_agreement,
    format_comparison_markdown,
    format_markdown,
)
from app.calibration.dataset import coverage_report, load_manifest  # noqa: E402
from app.calibration.human_scores import load_human_scores  # noqa: E402
from app.calibration.runner import run_llm_scoring  # noqa: E402


def cmd_check(args) -> int:
    clips = load_manifest(Path(args.dataset))
    report = coverage_report(clips)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    if not report["meets_target"]:
        print(
            "\nNot yet at the #2 target (>=20 clips, >=3 role families, all of "
            "strong/medium/weak present).",
            file=sys.stderr,
        )
        return 1
    print("\nDataset meets the #2 coverage target.")
    return 0


def cmd_score(args) -> int:
    dataset_dir = Path(args.dataset)
    clips = load_manifest(dataset_dir)

    def progress(i, total, clip_id):
        print(f"[{i}/{total}] scoring {clip_id}…", file=sys.stderr)

    scores, raw = run_llm_scoring(clips, dataset_dir, progress=progress)

    model_names = {r.model_name for r in raw}
    if model_names == {"stub"}:
        print(
            "\nEvery clip came back as the stub model — no LLM is configured, so "
            "these scores are meaningless. Set ANTHROPIC_API_KEY (or "
            "EVAL_PROVIDER=ollama) and re-run.",
            file=sys.stderr,
        )
        return 1

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(
            {"model_names": sorted(model_names), "scores": scores, "raw": [asdict(r) for r in raw]},
            indent=2,
            ensure_ascii=False,
        )
    )
    print(f"Wrote {len(scores)} clip scores to {out}", file=sys.stderr)
    return 0


def cmd_report(args) -> int:
    payload = json.loads(Path(args.llm_scores).read_text())
    llm_scores = payload["scores"]
    model_name = ", ".join(payload.get("model_names", [])) or "unknown"

    human_ratings = load_human_scores(Path(args.human_scores))
    report = compute_agreement(llm_scores, human_ratings)

    if report.n_clips == 0:
        print(
            "No clip_id appears in BOTH the LLM scores and the human CSV — check "
            "that the raters used the manifest's clip_ids.",
            file=sys.stderr,
        )
        return 1

    markdown = format_markdown(report, model_name=model_name)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(markdown)
    print(markdown)
    print(f"Wrote report to {out}", file=sys.stderr)
    return 0


def cmd_compare(args) -> int:
    """Issue #4: same human CSV, two rounds of LLM scores — did the prompt
    change move ρ up and bias toward zero?"""
    human_ratings = load_human_scores(Path(args.human_scores))

    payload_a = json.loads(Path(args.a).read_text())
    payload_b = json.loads(Path(args.b).read_text())
    report_a = compute_agreement(payload_a["scores"], human_ratings)
    report_b = compute_agreement(payload_b["scores"], human_ratings)

    if report_a.n_clips == 0 or report_b.n_clips == 0:
        print("One of the score files shares no clip_ids with the human CSV.", file=sys.stderr)
        return 1

    markdown = format_comparison_markdown(
        report_a, report_b, label_a=args.label_a, label_b=args.label_b
    )
    print(markdown)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(markdown)
        print(f"Wrote comparison to {out}", file=sys.stderr)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="validate dataset manifest + coverage")
    p_check.add_argument("--dataset", required=True)
    p_check.set_defaults(func=cmd_check)

    p_score = sub.add_parser("score", help="run the LLM judge over the dataset")
    p_score.add_argument("--dataset", required=True)
    p_score.add_argument("--out", default="build/llm_scores.json")
    p_score.set_defaults(func=cmd_score)

    p_report = sub.add_parser("report", help="compute LLM-vs-human agreement")
    p_report.add_argument("--dataset", required=True)
    p_report.add_argument("--llm-scores", required=True)
    p_report.add_argument("--human-scores", required=True)
    p_report.add_argument("--out", default="docs/calibration-report.md")
    p_report.set_defaults(func=cmd_report)

    p_compare = sub.add_parser("compare", help="before/after two rounds of LLM scores (#4)")
    p_compare.add_argument("--human-scores", required=True)
    p_compare.add_argument("--a", required=True, help="llm_scores.json from the earlier round")
    p_compare.add_argument("--b", required=True, help="llm_scores.json from the newer round")
    p_compare.add_argument("--label-a", default="before")
    p_compare.add_argument("--label-b", default="after")
    p_compare.add_argument("--out", default="")
    p_compare.set_defaults(func=cmd_compare)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())

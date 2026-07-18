import json
from pathlib import Path

import pytest

from app.calibration.agreement import (
    compute_agreement,
    format_comparison_markdown,
    format_markdown,
)
from app.calibration.dataset import DatasetError, coverage_report, load_manifest
from app.calibration.human_scores import (
    HumanRating,
    HumanScoreError,
    load_human_scores,
    mean_scores_by_clip,
)

FIXTURE = Path(__file__).parent / "fixtures" / "calibration"


# --- dataset manifest -------------------------------------------------------


def test_load_manifest_reads_fixture():
    clips = load_manifest(FIXTURE)
    assert [c.clip_id for c in clips] == ["example_001", "example_002", "example_003"]
    assert clips[0].role_family == "backend"
    assert clips[0].expected_tier == "strong"
    assert clips[0].transcript.startswith("In my last role")


def test_manifest_rejects_duplicate_clip_ids(tmp_path):
    (tmp_path / "manifest.json").write_text(
        json.dumps(
            {
                "clips": [
                    {"clip_id": "a", "question": "Q", "transcript": "T"},
                    {"clip_id": "a", "question": "Q", "transcript": "T"},
                ]
            }
        )
    )
    with pytest.raises(DatasetError, match="duplicate clip_id"):
        load_manifest(tmp_path)


def test_manifest_rejects_bad_tier(tmp_path):
    (tmp_path / "manifest.json").write_text(
        json.dumps({"clips": [{"clip_id": "a", "question": "Q", "transcript": "T", "expected_tier": "amazing"}]})
    )
    with pytest.raises(DatasetError, match="expected_tier"):
        load_manifest(tmp_path)


def test_manifest_rejects_clip_with_neither_audio_nor_transcript(tmp_path):
    (tmp_path / "manifest.json").write_text(json.dumps({"clips": [{"clip_id": "a", "question": "Q"}]}))
    with pytest.raises(DatasetError, match="audio_file or a transcript"):
        load_manifest(tmp_path)


def test_coverage_report_flags_the_fixture_as_below_target():
    # The fixture is a 3-clip shape example, not the real 20+ clip dataset.
    report = coverage_report(load_manifest(FIXTURE))
    assert report["total_clips"] == 3
    assert report["meets_target"] is False
    assert report["by_role_family"] == {"backend": 2, "data": 1}


# --- human scores -----------------------------------------------------------


def test_load_human_scores_reads_fixture():
    ratings = load_human_scores(FIXTURE / "human_scores.csv")
    assert len(ratings) == 6
    assert {r.rater_id for r in ratings} == {"alice", "bob"}


def test_human_scores_reject_out_of_range_value(tmp_path):
    csv_path = tmp_path / "h.csv"
    csv_path.write_text(
        "clip_id,rater_id,star_situation,star_task,star_action,star_result,structure_score,jd_match_score\n"
        "c1,alice,99,10,10,10,80,80\n"  # star_situation max is 25
    )
    with pytest.raises(HumanScoreError, match="out of range"):
        load_human_scores(csv_path)


def test_human_scores_reject_empty_cell_rather_than_zeroing_it(tmp_path):
    csv_path = tmp_path / "h.csv"
    csv_path.write_text(
        "clip_id,rater_id,star_situation,star_task,star_action,star_result,structure_score,jd_match_score\n"
        "c1,alice,,10,10,10,80,80\n"
    )
    with pytest.raises(HumanScoreError, match="is empty"):
        load_human_scores(csv_path)


def test_human_scores_reject_duplicate_rating(tmp_path):
    csv_path = tmp_path / "h.csv"
    csv_path.write_text(
        "clip_id,rater_id,star_situation,star_task,star_action,star_result,structure_score,jd_match_score\n"
        "c1,alice,10,10,10,10,80,80\n"
        "c1,alice,12,10,10,10,80,80\n"
    )
    with pytest.raises(HumanScoreError, match="duplicate rating"):
        load_human_scores(csv_path)


def test_mean_scores_by_clip_averages_raters():
    ratings = load_human_scores(FIXTURE / "human_scores.csv")
    means = mean_scores_by_clip(ratings)
    # example_001: alice structure 90, bob 88 -> 89
    assert means["example_001"]["structure_score"] == pytest.approx(89.0)
    assert means["example_001"]["n_raters"] == 2
    # star_total is the sum of the four averaged STAR dims.
    assert means["example_001"]["star_total"] == pytest.approx(23.5 + 21 + 24.5 + 23.5)


# --- agreement math ---------------------------------------------------------


def _rating(clip_id: str, rater: str, structure: int, jd: int = 50) -> HumanRating:
    return HumanRating(
        clip_id=clip_id,
        rater_id=rater,
        scores={
            "star_situation": 10,
            "star_task": 10,
            "star_action": 10,
            "star_result": 10,
            "structure_score": structure,
            "jd_match_score": jd,
        },
    )


def _llm(structure: int, jd: int = 50) -> dict:
    return {
        "star_situation": 10,
        "star_task": 10,
        "star_action": 10,
        "star_result": 10,
        "star_total": 40,
        "structure_score": structure,
        "jd_match_score": jd,
    }


def test_perfect_agreement_gives_correlation_of_one():
    llm = {"c1": _llm(20), "c2": _llm(50), "c3": _llm(80), "c4": _llm(95)}
    humans = [_rating(c, "alice", s) for c, s in [("c1", 20), ("c2", 50), ("c3", 80), ("c4", 95)]]

    report = compute_agreement(llm, humans)
    structure = report.by_name("structure_score")

    assert structure.pearson == pytest.approx(1.0)
    assert structure.spearman == pytest.approx(1.0)
    assert structure.bias == pytest.approx(0.0)


def test_inverted_ranking_gives_negative_correlation():
    # LLM ranks these exactly backwards from the humans.
    llm = {"c1": _llm(95), "c2": _llm(80), "c3": _llm(50), "c4": _llm(20)}
    humans = [_rating(c, "alice", s) for c, s in [("c1", 20), ("c2", 50), ("c3", 80), ("c4", 95)]]

    structure = compute_agreement(llm, humans).by_name("structure_score")
    # Ranks are perfectly inverted, so Spearman is exactly -1. Pearson is only
    # near -1 (the two score series aren't an exact linear reflection).
    assert structure.spearman == pytest.approx(-1.0)
    assert structure.pearson < -0.9


def test_bias_catches_a_lenient_model_that_still_ranks_perfectly():
    # LLM ranks identically to the humans but scores everyone +20 — this is the
    # local-model leniency failure mode, and correlation alone can't see it.
    llm = {"c1": _llm(40), "c2": _llm(70), "c3": _llm(90)}
    humans = [_rating(c, "alice", s) for c, s in [("c1", 20), ("c2", 50), ("c3", 70)]]

    structure = compute_agreement(llm, humans).by_name("structure_score")
    assert structure.pearson == pytest.approx(1.0)  # ranking is perfect...
    assert structure.bias == pytest.approx(20.0)  # ...but it's 20 points generous


def test_zero_variance_reports_undefined_not_zero():
    # Every clip scored the same (e.g. all knowledge questions -> STAR all 0).
    llm = {"c1": _llm(50), "c2": _llm(50), "c3": _llm(50)}
    humans = [_rating(c, "alice", 50) for c in ["c1", "c2", "c3"]]

    structure = compute_agreement(llm, humans).by_name("structure_score")
    assert structure.pearson is None
    assert "undefined" in structure.note


def test_too_few_clips_reports_a_note_instead_of_a_bogus_correlation():
    llm = {"c1": _llm(20), "c2": _llm(80)}
    humans = [_rating("c1", "alice", 20), _rating("c2", "alice", 80)]

    structure = compute_agreement(llm, humans).by_name("structure_score")
    assert structure.pearson is None
    assert ">=3 clips" in structure.note


def test_inter_rater_ceiling_is_computed_from_the_humans_only():
    # alice and bob rank the clips identically -> ceiling 1.0.
    llm = {"c1": _llm(30), "c2": _llm(60), "c3": _llm(90)}
    humans = [
        _rating("c1", "alice", 20), _rating("c2", "alice", 50), _rating("c3", "alice", 80),
        _rating("c1", "bob", 25), _rating("c2", "bob", 55), _rating("c3", "bob", 85),
    ]

    report = compute_agreement(llm, humans)
    assert report.n_raters == 2
    assert report.by_name("structure_score").inter_rater_pearson == pytest.approx(1.0)


def test_only_clips_scored_by_both_sides_are_compared():
    llm = {"c1": _llm(20), "c2": _llm(50), "c3": _llm(80), "extra": _llm(99)}
    humans = [_rating(c, "alice", s) for c, s in [("c1", 20), ("c2", 50), ("c3", 80)]]

    report = compute_agreement(llm, humans)
    assert report.n_clips == 3  # "extra" has no human rating, so it's dropped


def test_format_markdown_includes_headline_numbers():
    llm = {"c1": _llm(20), "c2": _llm(50), "c3": _llm(80)}
    humans = [_rating(c, "alice", s) for c, s in [("c1", 20), ("c2", 50), ("c3", 80)]]

    md = format_markdown(compute_agreement(llm, humans), model_name="claude-sonnet-4-6")
    assert "claude-sonnet-4-6" in md
    assert "structure_score" in md
    assert "Spearman" in md


def test_comparison_shows_improvement_direction():
    humans = [_rating(c, "alice", s) for c, s in [("c1", 20), ("c2", 50), ("c3", 80), ("c4", 60)]]
    # Round A ranks c4 wrongly (worst instead of middle); round B ranks all
    # four correctly and with zero offset.
    round_a = {"c1": _llm(40), "c2": _llm(60), "c3": _llm(90), "c4": _llm(30)}
    round_b = {"c1": _llm(20), "c2": _llm(50), "c3": _llm(80), "c4": _llm(60)}

    report_a = compute_agreement(round_a, humans)
    report_b = compute_agreement(round_b, humans)
    md = format_comparison_markdown(report_a, report_b, label_a="v1", label_b="v2")

    assert "v1 → v2" in md
    # Round B is perfect, so its structure rho is 1.00 and the delta is positive.
    structure_a = report_a.by_name("structure_score")
    structure_b = report_b.by_name("structure_score")
    assert structure_b.spearman == pytest.approx(1.0)
    assert structure_b.spearman > structure_a.spearman
    assert "↑" in md

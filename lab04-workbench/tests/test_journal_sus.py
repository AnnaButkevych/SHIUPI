import csv
import io

import pytest

from usability.sus import sus_score
from workbench.config import Settings, load_settings, missing_config
from workbench.journal import Journal


def test_journal_roundtrip_stats_and_csv(tmp_path):
    j = Journal(str(tmp_path / "j.db"))
    a = j.add_run(
        kind="team",
        query="q1",
        status="approved",
        llm_calls=4,
        tokens=100,
        seconds=2.0,
        kb_refs=["[[A#B]]"],
        yaml_valid=True,
    )
    b = j.add_run(
        kind="team", query="q2", status="approved", llm_calls=8, tokens=300, seconds=4.0
    )
    j.add_run(kind="kb_chat", query="q3", status="answered", llm_calls=1)
    j.set_rating(a, 1)
    j.set_rating(b, -1, "завелике")
    s = j.stats()
    assert (s.total, s.team_runs, s.kb_questions) == (3, 2, 1)
    assert (
        s.avg_llm_calls == 6
        and s.avg_seconds == 3
        and s.rated == 2
        and s.positive_pct == 50
    )
    rows = list(csv.DictReader(io.StringIO(j.export_csv())))
    assert [r["query"] for r in rows] == ["q1", "q2", "q3"] and rows[1][
        "comment"
    ] == "завелике"
    with pytest.raises(ValueError):
        j.set_rating(a, 5)


def test_missing_config_names_the_problem_without_leaking_values(tmp_path):
    assert len(missing_config(Settings())) == 3
    ok = Settings(
        api_key="SECRET-VALUE", vault=str(tmp_path), chroma_path=str(tmp_path)
    )
    assert missing_config(ok) == []
    assert "SECRET-VALUE" not in " ".join(
        missing_config(Settings(api_key="SECRET-VALUE"))
    )
    assert (
        load_settings(
            {"GEMINI_API_KEY": "k", "MAX_RUNS_PER_SESSION": "2"}
        ).max_runs_per_session
        == 2
    )


def test_sus_scoring_by_hand():
    assert sus_score([5, 1, 5, 1, 5, 1, 5, 1, 5, 1]) == 100.0  # ідеал
    assert sus_score([1, 5, 1, 5, 1, 5, 1, 5, 1, 5]) == 0.0  # найгірше
    assert sus_score([3] * 10) == 50.0
    assert sus_score([4, 2, 4, 2, 4, 2, 4, 2, 4, 2]) == 75.0
    with pytest.raises(ValueError):
        sus_score([3] * 9)
    with pytest.raises(ValueError):
        sus_score([6] + [3] * 9)

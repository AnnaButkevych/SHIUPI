import json

from eval.citations import check_trace, vault_index
from eval.retrieval import QueryResult, calibration, hit_at_k, mrr, recommend_threshold, run_queries
from kb.vaultcheck import check_vault


def test_hit_at_k_and_mrr_by_hand():
    res = [QueryResult("1", "q", ["A"], ["A", "B"], 0.1),            # rank 1
           QueryResult("2", "q", ["A"], ["B", "C", "A"], 0.2),       # rank 3
           QueryResult("3", "q", ["A"], ["B", "C", "D", "E", "A"], 0.3)]  # rank 5: поза hit@4
    assert hit_at_k(res, 4) == 2 / 3
    assert abs(mrr(res) - (1 + 1 / 3 + 1 / 5) / 3) < 1e-9


def test_calibration_and_recommended_threshold():
    ins = [QueryResult("a", "q", ["X"], ["X"], 0.25), QueryResult("b", "q", ["X"], ["X"], 0.40)]
    outs = [QueryResult("o", "q", [], ["Y"], 0.55)]
    rows = calibration(ins, outs)
    by_t = {r["threshold"]: r for r in rows}
    assert by_t[0.3]["accepted_in_base"] == 1 and by_t[0.3]["false_accepts"] == 0
    assert by_t[0.55]["false_accepts"] == 1
    assert recommend_threshold(rows) == 0.4     # найменший поріг з повним recall і без хибних прийнять


def test_run_queries_on_real_index(kb):
    res = run_queries(kb.collection, kb.embedder,
                      [{"id": "q1", "query": "Rebase переносить коміти на нову базу", "expected": ["Rebase"]}])
    assert res[0].ranked_titles[0] == "Rebase"


def test_citation_checker(vault):
    index = vault_index(vault)
    good = {"goal": "g", "final_answer": "Так [[Rebase#Що робить]].",
            "trace": [{"observation": '<fragment source="[[Rebase#Що робить]]" distance="0.1">x</fragment>'}]}
    invented = {"goal": "g", "final_answer": "Так [[Rebase#Вигаданий розділ]].",
                "trace": [{"observation": '<fragment source="[[Rebase#Що робить]]">x</fragment>'}]}
    unseen = {"goal": "g", "final_answer": "Так [[Merge#Що робить]].",
              "trace": [{"observation": '<fragment source="[[Rebase#Що робить]]">x</fragment>'}]}
    declined = {"goal": "g", "final_answer": "У базі знань немає інформації.",
                "trace": [{"observation": "NOT_FOUND: nothing"}]}
    assert check_trace(good, index)["status"] == "OK"
    assert check_trace(invented, index)["status"] == "FAIL"     # розділу немає у сховищі
    assert check_trace(unseen, index)["status"] == "FAIL"       # агент цього фрагмента не бачив
    assert check_trace(declined, index)["status"] == "DECLINED"


def test_vaultcheck_flags_small_vault_and_missing_links(vault):
    problems = check_vault(vault, min_notes=15)
    assert any(p.startswith("notes: 3") for p in problems)
    (vault / "Alpha" / "Lonely.md").write_text("---\ntags: [x]\nsource: s\nupdated: 2026-01-01\n---\n## A\nt\n\n## B\nt\n",
                                              encoding="utf-8")
    assert any("Lonely.md: no wikilinks" in p for p in check_vault(vault, min_notes=1))

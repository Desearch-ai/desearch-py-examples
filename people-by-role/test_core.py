"""Invented people only."""
import core


def person(pid, score, verified=True, checks=None, enrichment="ok", **extra):
    return {"id": pid, "platform": "linkedin", "handle": pid, "url": f"https://example.com/in/{pid}",
            "name": f"Person {pid}", "location": "Example City", "avatar_url": "https://example.com/a.png",
            "contacts": [{"type": "email", "value": f"{pid}@example.com"}],
            "attributes": {"headline": "Head of Data at Example Co", "company": "Example Co", "enrichment": enrichment},
            "score": None if score is None else {"value": score, "summary": "leads a data team", "fully_verified": verified,
                                                  "criteria_checks": checks if checks is not None else []},
            **extra}


def test_request_body_with_filters():
    assert core.build_request("Heads of data at fintech companies", 5, 60, ["DE"]) == {
        "query": "Heads of data at fintech companies", "count": 5, "min_score": 60, "filters": {"countries": ["DE"]}}


def test_request_body_without_optional_fields():
    assert core.build_request("Heads of data", 5) == {"query": "Heads of data", "count": 5}
    assert core.build_request("Heads of data", 5, 0, []) == {"query": "Heads of data", "count": 5, "min_score": 0}


def test_sorted_by_score_unknown_last_and_deduped():
    rows = core.people([person("b", 70), person("c", None), person("a", 70), person("d", 91), person("d", 91)])
    assert [r["url"].rsplit("/", 1)[1] for r in rows] == ["d", "a", "b", "c"]


def test_missing_and_null_values_are_unknown_not_false_or_zero():
    p = {"id": "x", "score": {"value": None, "fully_verified": None}, "attributes": {}}
    row = core.person_row(p)
    for k in ("score", "fully_verified", "enrichment", "name", "headline", "company", "location", "url",
              "score_summary", "unconfirmed"):
        assert row[k] == "unknown", k
    assert core.person_row({"id": "y"})["score"] == "unknown"


def test_real_false_and_zero_are_kept():
    row = core.person_row(person("z", 0, verified=False))
    assert row["score"] == 0 and row["fully_verified"] is False


def test_unconfirmed_lists_checks_not_met_and_disqualifiers_that_apply():
    checks = [{"criterion": "Role: head of data", "verdict": "met", "quote": "Head of Data", "reason": "headline"},
              {"criterion": "Sector: fintech", "verdict": "unknown", "quote": None, "reason": "No post shows it."},
              {"criterion": "Location: Germany", "verdict": "not_met", "reason": "lives elsewhere"},
              {"criterion": "Works at a bank", "verdict": "met", "is_disqualifier": True, "reason": "current role"},
              {"criterion": "Recruiter", "verdict": "not_met", "is_disqualifier": True},
              {"criterion": "Student", "verdict": None, "is_disqualifier": True}]
    assert core.unconfirmed(checks) == ["Sector: fintech: unknown (No post shows it.)",
                                        "Location: Germany: not_met (lives elsewhere)",
                                        "Works at a bank: disqualifier applies (current role)",
                                        "Student: disqualifier unknown"]
    assert core.unconfirmed([{"criterion": "Role", "verdict": "met"}]) == []
    assert core.unconfirmed([]) == "unknown" and core.unconfirmed(None) == "unknown"


def test_no_contacts_photos_or_quotes_in_output():
    checks = [{"criterion": "Role", "verdict": "met", "quote": "SECRET QUOTE"}]
    text = core.to_csv(core.people([person("a", 80, checks=checks)]))
    assert "@" not in text and "a.png" not in text and "SECRET QUOTE" not in text


def test_csv_columns_and_lists():
    assert core.to_csv([]).strip() == ",".join(core.COLUMNS)
    rows = core.people([person("a", 80), person("b", 70, checks=[{"criterion": "Role", "verdict": "met"}])])
    lines = core.to_csv(rows).splitlines()
    assert lines[1].endswith(",unknown") and lines[2].endswith(",none")


def test_task_end_states():
    assert core.task_ended({"status": "partial"}) and not core.task_ended({"status": "pausing"})


def test_failed_task_is_a_problem():
    p = core.task_problem({"status": "failed", "completion_reason": "failed", "result_count": 0,
                           "errors": [{"code": "search_unavailable", "message": "every search failed"}]})
    assert "task failed" in p and "search_unavailable" in p


def test_zero_people_is_a_problem_not_an_empty_success():
    p = core.task_problem({"status": "completed", "completion_reason": "zero_qualified", "result_count": 0})
    assert "0 people" in p and "none fit" in p
    assert "0 people" in core.task_problem({"status": "partial", "completion_reason": "failed", "result_count": 0})


def test_completed_task_with_people_is_fine():
    assert core.task_problem({"status": "completed", "completion_reason": "count_reached", "result_count": 5}) is None


def test_http_problem_messages():
    assert core.http_problem(202, {}) is None
    assert core.http_problem(402, {"detail": "low"}) == "HTTP 402 (not enough credits for the reservation): low"
    assert "--resume" in core.http_problem(0, {"detail": "timed out"})


def test_warning_lines():
    t = {"warnings": [{"code": "partial_enrichment", "attempted": 8, "failed": 2}, {"code": "other", "message": "m"}]}
    assert core.warning_lines(t) == ["partial_enrichment: 2 of 8 profiles could not be read", "other: m"]
    assert core.warning_lines({"warnings": None}) == []


def test_final_cost_only_when_settled():
    assert core.final_cost({"settlement": {"state": "settled", "final_cost_usd": 0.075}}) == (0.075, "settled")
    assert core.final_cost({"settlement": {"state": "pending", "final_cost_usd": None}}) == (None, "pending")

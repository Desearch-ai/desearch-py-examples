import core


def company(domain, score, country="DE", name=None, summary="fits"):
    return {"domain": domain, "name": name or domain.split(".")[0].title(), "location": {"country": country},
            "score": None if score is None else {"value": score, "summary": summary},
            "emails": [{"value": "x@" + domain}], "people": [{"name": "Somebody"}]}


def test_request_body_has_query_count_filters_and_min_score():
    assert core.build_request("payments startups in Berlin", 5, ["DE"], ["email"], 60) == {
        "query": "payments startups in Berlin", "count": 5,
        "filters": {"countries": ["DE"], "require": ["email"]}, "min_score": 60}


def test_shortlist_sorted_by_score_then_domain_and_missing_score_last():
    rows = core.shortlist([company("b.com", 70), company("c.com", None), company("a.com", 70), company("d.com", 91)])
    assert [r["domain"] for r in rows] == ["d.com", "a.com", "b.com", "c.com"]


def test_shortlist_keeps_only_company_fields_and_dedupes():
    rows = core.shortlist([company("a.com", 80, summary=" good fit "), company("a.com", 80)])
    assert rows == [{"domain": "a.com", "name": "A", "country": "DE", "score": 80, "score_summary": "good fit"}]
    assert "@" not in core.to_csv(rows) and "Somebody" not in core.to_csv(rows)


def test_csv_columns():
    assert core.to_csv([]).strip() == "domain,name,country,score,score_summary"


def test_task_end_states():
    assert core.task_ended({"status": "partial"}) and not core.task_ended({"status": "running"})


def test_failed_task_is_a_problem():
    p = core.task_problem({"status": "failed", "completion_reason": "failed", "result_count": 0,
                           "errors": [{"code": "search_unavailable", "message": "every search failed"}]})
    assert "task failed" in p and "search_unavailable" in p


def test_zero_companies_is_a_problem_not_an_empty_success():
    p = core.task_problem({"status": "completed", "completion_reason": "zero_qualified", "result_count": 0})
    assert "0 companies" in p and "none fit" in p


def test_completed_task_with_companies_is_fine():
    assert core.task_problem({"status": "completed", "completion_reason": "count_reached", "result_count": 5}) is None


def test_http_problem_messages():
    assert core.http_problem(202, {}) is None
    assert core.http_problem(402, {"detail": "low"}) == "HTTP 402 (not enough credits for the reservation): low"
    assert "--resume" in core.http_problem(0, {"detail": "timed out"})


def test_final_cost_only_when_settled():
    assert core.final_cost({"settlement": {"state": "settled", "final_cost_usd": 0.225}}) == (0.225, "settled")
    assert core.final_cost({"settlement": {"state": "pending", "final_cost_usd": None}}) == (None, "pending")

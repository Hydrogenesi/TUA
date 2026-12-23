from datetime import date

import pytest
from crewai import TaskOutput
from pydantic import ValidationError

from my_first_flow.guardrails import findings_guardrail
from my_first_flow.llms import REQUEST_TIMEOUT_SECONDS, build_llm
from my_first_flow.main import BriefState
from my_first_flow.models import Finding, ResearchFindings
from my_first_flow.tools.source_search import SourceSearchTool


def test_model_must_be_configured():
    with pytest.raises(RuntimeError, match="MODEL"):
        build_llm("writer")


def test_llm_uses_role_override_and_timeout(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "offline")
    monkeypatch.setenv("MODEL", "anthropic/claude-sonnet-5-6")
    monkeypatch.setenv("WRITER_MODEL", "anthropic/claude-haiku-5-5")
    assert build_llm("researcher").model == "claude-sonnet-5-6"
    assert build_llm("writer").model == "claude-haiku-5-5"
    assert build_llm("writer").timeout == REQUEST_TIMEOUT_SECONDS


def test_source_cap_is_enforced_and_typographic_quotes_match():
    pages = {f"https://{i}.example": "It’s up 5% – sharply" for i in range(3)}
    found = ResearchFindings(findings=[
        Finding(claim="c", quote="It's up 5% - sharply", source_url=u) for u in pages])
    output = TaskOutput(description="", raw=found.model_dump_json(), agent="")
    ok, kept = findings_guardrail(pages, 2)(output)
    assert ok and len(kept.findings) == 2


def test_input_limits():
    for bad in ({"max_sources": 0}, {"recency_days": 0}):
        with pytest.raises(ValidationError):
            BriefState(topic="x", **bad)


def test_search_is_never_cached():
    tool = SourceSearchTool(start_date=date(2026, 1, 1))
    assert tool.cache_function({}, "result") is False

"""End-to-end runs of the flow with a stub LLM, stub search and stub Notion."""

import json
from datetime import date, timedelta

import pytest
from crewai.tools import BaseTool
from stub_llm import StubLLM, prompt_text, tool_call

from my_first_flow.crews.publish_crew import publish_crew
from my_first_flow.crews.research_crew import research_crew
from my_first_flow.main import TEST_INPUTS, BriefState, ResearchBriefFlow
from my_first_flow.notion_guard import CONTENT_TOKEN
from my_first_flow.tools.source_search import SourceSearchTool

A, B = "https://a.example/report", "https://b.example/study"
PARENT = "11111111-1111-1111-1111-111111111111"
OTHER = "22222222-2222-2222-2222-222222222222"
PAGE = "33333333-3333-3333-3333-333333333333"


class FakeTavily:
    def __init__(self):
        self.calls = []

    def search(self, **kwargs):
        self.calls.append(kwargs)
        return {"results": [
            {"title": "Report A", "url": A, "content": "Traffic fell by 12% in year one."},
            {"title": "Study B", "url": B, "content": "Air quality improved slightly."},
        ]}


def finding(url, quote):
    return {"claim": quote, "quote": quote, "source_url": url, "source_title": "T"}


FINDINGS = {
    "findings": [
        finding(A, "Traffic fell by 12%"),
        finding(B, "Air quality improved slightly"),
        finding(A, "Traffic fell by 90%"),
        finding("https://made-up.example", "Invented"),
    ],
    "gaps": ["Effect on shops"],
}
BRIEF = {
    "title": "Congestion pricing",
    "key_points": [
        {"text": "Traffic fell 12% [7].", "source_urls": [B, A]},
        {"text": "Unsupported.", "source_urls": ["https://made-up.example"]},
    ],
    "sections": [
        {"heading": "Traffic", "paragraphs": [{"text": "It fell.", "source_urls": [A]}]},
        {"heading": "Empty", "paragraphs": [{"text": "No source.", "source_urls": []}]},
    ],
    "limitations": [],
}


@pytest.fixture
def run(monkeypatch):
    client = FakeTavily()
    original = SourceSearchTool.__init__

    def init(self, **kwargs):
        original(self, **kwargs)
        self.client = client

    monkeypatch.setattr(SourceSearchTool, "__init__", init)

    def _run(research, publish=(), inputs=None):
        llm = StubLLM(responses=list(research))
        publisher = StubLLM(responses=list(publish))
        monkeypatch.setattr(research_crew, "build_llm", lambda role: llm)
        monkeypatch.setattr(publish_crew, "build_llm", lambda role: publisher)
        flow = ResearchBriefFlow()
        return flow.kickoff(inputs=inputs or {"topic": "pricing"}), flow, llm, client

    return _run


SEARCH = tool_call("source_search", {"query": "pricing"})


def test_topic_is_required_but_flow_can_be_created():
    required = [n for n, f in BriefState.model_fields.items() if f.is_required()]
    assert required == ["topic"]
    with pytest.raises(ValueError, match="topic"):
        ResearchBriefFlow().kickoff()


def test_brief_keeps_only_supported_cited_text(run):
    result, flow, llm, client = run([SEARCH, FINDINGS, BRIEF], inputs=TEST_INPUTS)
    assert [f.quote for f in flow.state.findings.findings] == [
        "Traffic fell by 12%", "Air quality improved slightly"]
    text = result["markdown"]
    assert "- Traffic fell 12%. [1][2]" in text
    for dropped in ("Unsupported", "Empty", "made-up", "90%", "[7]"):
        assert dropped not in text
    assert "- Effect on shops" in text
    assert f"1. [T]({B})\n2. [T]({A})" in text
    assert result["source_count"] == 2
    assert result["published"] is False and result["notion_page_id"] is None
    expected = date.today() - timedelta(days=TEST_INPUTS["recency_days"])
    assert client.calls[0]["start_date"] == expected.isoformat()
    assert "{" + "topic}" not in prompt_text(llm.calls[0])
    assert "Traffic fell by 90%" not in prompt_text(llm.calls[-1])


def test_malformed_json_is_repaired_without_another_llm_call(run):
    broken = "Here you go:\n```json\n" + json.dumps(BRIEF)[:-1] + ",\n```"
    result, _, llm, _ = run([SEARCH, FINDINGS, broken])
    assert result["title"] == "Congestion pricing"
    assert len(llm.calls) == 3


def test_agent_retries_when_no_quote_is_real(run):
    invented = {"findings": [finding(A, "Not on the page")]}
    result, _, llm, _ = run([SEARCH, invented, FINDINGS, BRIEF])
    assert result["source_count"] == 2
    assert "copied exactly" in prompt_text(llm.calls[2])


class CreatePage(BaseTool):
    name: str = "notion_create_page_with_markdown"
    description: str = "Create a page"
    log: list = []
    fails: bool = False

    def _run(self, parent_page_id: str, title: str, markdown: str) -> str:
        self.log.append((parent_page_id, title, markdown))
        if self.fails:
            return "API request failed"
        return json.dumps({"id": PAGE, "url": "https://notion.so/p", "parent": parent_page_id})


class ReadPage(BaseTool):
    name: str = "notion_get_page_markdown"
    description: str = "Read a page"
    body: str = "# Congestion pricing"

    def _run(self, page_id: str) -> str:
        return self.body


class DeletePage(BaseTool):
    name: str = "notion_archive_notion_page"
    description: str = "Archive a page"
    log: list = []

    def _run(self, page_id: str) -> str:
        self.log.append(page_id)
        return "archived"


def create(parent=PARENT, markdown=CONTENT_TOKEN):
    return tool_call("notion_create_page_with_markdown",
                     {"parent_page_id": parent, "title": "Congestion pricing",
                      "markdown": markdown})


READ = tool_call("notion_get_page_markdown", {"page_id": PAGE})
RECEIPT = {"page_id": PAGE, "page_url": "https://notion.so/p"}


@pytest.fixture
def notion(monkeypatch):
    monkeypatch.setenv("NOTION_PARENT_PAGE_ID", PARENT)
    tools = [CreatePage(log=[]), ReadPage(), DeletePage(log=[])]
    monkeypatch.setattr("crewai.agent.core.Agent.get_platform_tools",
                        lambda self, apps: tools)
    return tools


def test_publish_writes_exact_brief_once_and_returns_id(run, notion):
    result, flow, _, _ = run([SEARCH, FINDINGS, BRIEF], [create(), create(), READ, RECEIPT])
    assert notion[0].log == [(PARENT, "Congestion pricing", flow.state.markdown)]
    assert result["published"] is True
    assert result["notion_page_id"] == PAGE.replace("-", "")


@pytest.mark.parametrize("call", [
    create(parent=OTHER),
    create(markdown="my own words"),
    create(markdown=f"{CONTENT_TOKEN} plus {OTHER}"),
    tool_call("notion_archive_notion_page", {"page_id": PARENT}),
])
def test_writes_outside_the_rules_are_blocked(run, notion, call):
    with pytest.raises(RuntimeError, match="Notion publish failed"):
        run([SEARCH, FINDINGS, BRIEF], [call, RECEIPT])
    assert notion[0].log == [] and notion[2].log == []


def test_flow_raises_when_notion_returns_no_id(run, notion):
    notion[0].fails = True
    with pytest.raises(RuntimeError, match="did not return that page ID"):
        run([SEARCH, FINDINGS, BRIEF], [create(), READ, RECEIPT])


def test_flow_raises_when_page_cannot_be_read_back(run, notion):
    with pytest.raises(RuntimeError, match="read back"):
        run([SEARCH, FINDINGS, BRIEF], [create(), RECEIPT])


def test_corrected_call_after_a_blocked_one_is_accepted(run, notion):
    result, _, _, _ = run(
        [SEARCH, FINDINGS, BRIEF], [create(parent=OTHER), create(), READ, RECEIPT])
    assert len(notion[0].log) == 1
    assert result["published"] is True

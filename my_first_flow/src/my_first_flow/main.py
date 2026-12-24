#!/usr/bin/env python
"""Research brief flow: search, write, check, render, and save to Notion."""

import json
import os
import sys
from datetime import date, timedelta
from typing import Any

from crewai.flow import Flow, listen, start
from pydantic import BaseModel, Field, model_validator

from my_first_flow.crews.publish_crew.publish_crew import PublishCrew
from my_first_flow.crews.research_crew.research_crew import ResearchCrew
from my_first_flow.models import BriefDraft, ResearchFindings
from my_first_flow.notion_guard import CONTENT_TOKEN, NotionWriteGuard
from my_first_flow.render import cited_urls, render_brief
from my_first_flow.tools.source_search import SourceSearchTool

TEST_INPUTS: dict[str, Any] = {
    "topic": "How congestion pricing affects city traffic and air quality",
    "audience": "city council members with no transport background",
    "focus_questions": [
        "How much did traffic change after the charge began?",
        "What happened to air quality?",
    ],
    "recency_days": 730,
    "max_sources": 5,
}


class BriefState(BaseModel):
    # Required input: no default.
    topic: str = Field(description="Subject of the research brief")
    # Optional inputs: default and description.
    audience: str = Field(
        default="general professional reader", description="Who the brief is for"
    )
    focus_questions: list[str] = Field(
        default_factory=list, description="Questions the brief should answer"
    )
    recency_days: int = Field(
        default=365, ge=1, description="Ignore sources older than this many days"
    )
    max_sources: int = Field(
        default=6, ge=1, le=20, description="Most sources the brief may use"
    )
    # Working fields: default, no description.
    findings: ResearchFindings = ResearchFindings()
    brief: BriefDraft | None = None
    markdown: str = ""
    notion_page_id: str = ""

    @model_validator(mode="before")
    @classmethod
    def _allow_creation_before_inputs(cls, data: Any) -> Any:
        """crewai creates the state before it applies inputs, so a required field
        would crash. The schema still marks `topic` required; `prepare` enforces it."""
        if isinstance(data, dict) and "topic" not in data:
            return {**data, "topic": ""}
        return data


class ResearchBriefFlow(Flow[BriefState]):
    @start()
    def prepare(self) -> None:
        self.state.topic = self.state.topic.strip()
        if not self.state.topic:
            raise ValueError("Missing required input: topic")

    @listen(prepare)
    def research_and_write(self) -> None:
        today = date.today()
        start_date = today - timedelta(days=self.state.recency_days)
        search_tool = SourceSearchTool(start_date=start_date)
        crew = ResearchCrew(search_tool, self.state.max_sources).crew()
        result = crew.kickoff(
            inputs={
                "topic": self.state.topic,
                "audience": self.state.audience,
                "focus_questions": "; ".join(self.state.focus_questions)
                or "What are the most important facts, and what is disputed?",
                "today": today.isoformat(),
                "start_date": start_date.isoformat(),
                "max_sources": self.state.max_sources,
            }
        )
        findings, brief = (output.pydantic for output in result.tasks_output)
        if not isinstance(findings, ResearchFindings) or not isinstance(brief, BriefDraft):
            raise RuntimeError("The research crew did not return a structured brief.")
        self.state.findings = findings
        self.state.brief = brief

    @listen(research_and_write)
    def render(self) -> None:
        self.state.markdown = render_brief(self.state.brief, self.state.findings)

    @listen(render)
    def publish(self) -> dict[str, Any]:
        """Save to Notion. Without NOTION_PARENT_PAGE_ID nothing is written."""
        parent_page_id = os.getenv("NOTION_PARENT_PAGE_ID", "").strip()
        if parent_page_id:
            title = self.state.brief.title
            crew = PublishCrew().crew()
            with NotionWriteGuard(
                crew.agents[0], parent_page_id, self.state.markdown
            ) as guard:
                receipt = crew.kickoff(
                    inputs={
                        "title": title,
                        "parent_page_id": parent_page_id,
                        "content_token": CONTENT_TOKEN,
                    }
                ).pydantic
            self.state.notion_page_id = guard.verify(
                receipt.page_id if receipt else "", title
            )
        return {
            "title": self.state.brief.title,
            "markdown": self.state.markdown,
            "source_count": len(cited_urls(self.state.brief)),
            "word_count": len(self.state.markdown.split()),
            "published": bool(self.state.notion_page_id),
            "notion_page_id": self.state.notion_page_id or None,
        }


def kickoff() -> None:
    """Run with TEST_INPUTS, or with a JSON object given as the first argument."""
    inputs = json.loads(sys.argv[1]) if len(sys.argv) > 1 else TEST_INPUTS
    result = ResearchBriefFlow().kickoff(inputs=inputs)
    print(json.dumps(result, indent=2, ensure_ascii=False))


def plot() -> None:
    print(ResearchBriefFlow().plot("research_brief_flow.html", show=False))


if __name__ == "__main__":
    kickoff()

"""Rules that must always hold. They fix the answer, and only retry if nothing is left.

crewai runs guardrails on the raw text, before `output_pydantic` conversion, so each
guardrail parses (and repairs) the JSON itself.
"""

import re
from collections.abc import Callable
from typing import Any

from crewai import TaskOutput

from my_first_flow.converters import repair_json
from my_first_flow.models import BriefDraft, CitedText, ResearchFindings

GuardrailResult = tuple[bool, Any]
_INLINE_CITATION = re.compile(r"\s*(?:\[\d+(?:\s*,\s*\d+)*\]|\(?https?://[^\s)]+\)?)")
_PUNCTUATION = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-"})


def _normalize(text: str) -> str:
    return " ".join(text.translate(_PUNCTUATION).split()).casefold()


def findings_guardrail(
    retrieved: dict[str, str], max_sources: int
) -> Callable[[TaskOutput], GuardrailResult]:
    """Keep findings whose quote is in a page the search returned; cap the sources."""

    def check(output: TaskOutput) -> GuardrailResult:
        findings = repair_json(output.raw, ResearchFindings)
        if findings is None:
            return False, "Return the findings as JSON matching the schema."
        kept, sources = [], set()
        for finding in findings.findings:
            quote = _normalize(finding.quote)
            page = _normalize(retrieved.get(finding.source_url, ""))
            if not quote or quote not in page:
                continue
            if finding.source_url not in sources and len(sources) >= max_sources:
                continue
            sources.add(finding.source_url)
            kept.append(finding)
        if not kept:
            return False, (
                "No finding had a quote copied exactly from a search result. Use the "
                "search tool, then copy each quote and URL from its results."
            )
        return True, ResearchFindings(findings=kept, gaps=findings.gaps)

    return check


def _allowed_urls(output: TaskOutput | None) -> set[str]:
    findings = output.pydantic if output else None
    if not isinstance(findings, ResearchFindings):
        return set()
    return {finding.source_url for finding in findings.findings}


def brief_guardrail(
    research_output: Callable[[], TaskOutput | None],
) -> Callable[[TaskOutput], GuardrailResult]:
    """Drop unknown citations, then any statement left without a source."""

    def check(output: TaskOutput) -> GuardrailResult:
        brief = repair_json(output.raw, BriefDraft)
        if brief is None:
            return False, "Return the brief as JSON matching the schema."
        allowed = _allowed_urls(research_output())

        def cited(items: list[CitedText]) -> list[CitedText]:
            kept = []
            for item in items:
                urls = [u for u in dict.fromkeys(item.source_urls) if u in allowed]
                text = _INLINE_CITATION.sub("", item.text).strip()
                if urls and text:
                    kept.append(CitedText(text=text, source_urls=urls))
            return kept

        brief.key_points = cited(brief.key_points)
        for section in brief.sections:
            section.paragraphs = cited(section.paragraphs)
        brief.sections = [s for s in brief.sections if s.paragraphs]
        if not brief.key_points or not brief.sections:
            return False, (
                "Every key point and paragraph needs source_urls taken from the "
                "findings. Include at least one key point and one section."
            )
        return True, brief

    return check

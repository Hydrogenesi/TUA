"""Turns the structured brief into Markdown. Code assigns every number and link."""

from my_first_flow.models import BriefDraft, CitedText, ResearchFindings


def cited_urls(brief: BriefDraft) -> list[str]:
    """Cited URLs in order of first use."""
    items = [*brief.key_points, *(p for s in brief.sections for p in s.paragraphs)]
    return list(dict.fromkeys(url for item in items for url in item.source_urls))


def render_brief(brief: BriefDraft, findings: ResearchFindings) -> str:
    urls = cited_urls(brief)
    numbers = {url: index for index, url in enumerate(urls, start=1)}
    titles = {f.source_url: f.source_title for f in findings.findings}

    def cite(item: CitedText) -> str:
        marks = "".join(f"[{n}]" for n in sorted(numbers[u] for u in item.source_urls))
        return f"{item.text} {marks}"

    lines = [f"# {brief.title}", "", "## Key points", ""]
    lines += [f"- {cite(item)}" for item in brief.key_points]
    for section in brief.sections:
        lines += ["", f"## {section.heading}"]
        for paragraph in section.paragraphs:
            lines += ["", cite(paragraph)]
    limitations = list(dict.fromkeys([*brief.limitations, *findings.gaps]))
    if limitations:
        lines += ["", "## Limitations", "", *(f"- {item}" for item in limitations)]
    lines += ["", "## Sources", ""]
    lines += [f"{numbers[u]}. [{titles.get(u) or u}]({u})" for u in urls]
    return "\n".join(lines) + "\n"

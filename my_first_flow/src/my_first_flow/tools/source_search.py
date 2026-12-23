"""Tavily search that enforces the recency window and remembers what it returned."""

import json
from collections.abc import Callable
from datetime import date

from crewai_tools import TavilySearchTool
from pydantic import Field


def _never_cache(*_: object) -> bool:
    return False


class SourceSearchTool(TavilySearchTool):
    name: str = "Source Search"
    description: str = (
        "Search the web. Returns JSON results with title, url and content. "
        "Quote only from the returned content."
    )
    cache_function: Callable[..., bool] = _never_cache
    start_date: date = Field(description="Ignore sources older than this date")
    retrieved: dict[str, str] = Field(
        default_factory=dict, description="Text returned so far, by URL"
    )

    def _run(self, query: str) -> str:
        response = self.client.search(
            query=query,
            search_depth="advanced",
            max_results=self.max_results,
            start_date=self.start_date.isoformat(),
            timeout=self.timeout,
        )
        results = []
        for item in response.get("results", []):
            content = (item.get("content") or "")[: self.max_content_length_per_result]
            url = item["url"]
            self.retrieved[url] = f"{self.retrieved.get(url, '')}\n{content}"
            results.append(
                {"title": item.get("title") or url, "url": url, "content": content}
            )
        return json.dumps({"results": results}, indent=2)

    async def _arun(self, query: str) -> str:
        return self._run(query)

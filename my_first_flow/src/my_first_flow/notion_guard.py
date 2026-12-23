"""Code-level control over what the publisher agent may write to Notion."""

import re
from typing import Any

from crewai.hooks import (
    ToolCallHookContext,
    register_after_tool_call_hook,
    register_before_tool_call_hook,
    unregister_after_tool_call_hook,
    unregister_before_tool_call_hook,
)

CONTENT_TOKEN = "{{BRIEF_MARKDOWN}}"
CREATE_ACTION = "create_page_with_markdown"
READ_ACTION = "get_page_markdown"
_ID = re.compile(
    r"[0-9a-f]{8}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{12}", re.IGNORECASE
)


def page_ids(text: str) -> set[str]:
    return {match.replace("-", "").lower() for match in _ID.findall(text)}


def _strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for item in value.values() for s in _strings(item)]
    if isinstance(value, list):
        return [s for item in value for s in _strings(item)]
    return []


def _insert(value: Any, content: str) -> Any:
    if isinstance(value, str):
        return value.replace(CONTENT_TOKEN, content)
    if isinstance(value, dict):
        return {key: _insert(item, content) for key, item in value.items()}
    if isinstance(value, list):
        return [_insert(item, content) for item in value]
    return value


class NotionWriteGuard:
    """Allow one page, under the configured parent, with the exact brief as its body.

    The agent passes a token instead of the text, so it can't alter the brief.
    Hooks are process-wide, so every check is limited to this run's own agent.
    """

    def __init__(self, agent: Any, parent_page_id: str, content: str) -> None:
        parents = page_ids(parent_page_id)
        if len(parents) != 1:
            raise ValueError("NOTION_PARENT_PAGE_ID must contain exactly one page ID.")
        self._agent_id = agent.id
        self._parents = parents
        self._content = content
        self._create_attempted = False
        self.created_result = ""
        self.read_result = ""

    def __enter__(self) -> "NotionWriteGuard":
        register_before_tool_call_hook(self.before)
        register_after_tool_call_hook(self.after)
        return self

    def __exit__(self, *_: object) -> None:
        unregister_before_tool_call_hook(self.before)
        unregister_after_tool_call_hook(self.after)

    def _is_mine(self, context: ToolCallHookContext) -> bool:
        return getattr(context.agent, "id", None) == self._agent_id

    def before(self, context: ToolCallHookContext) -> bool | None:
        if not self._is_mine(context):
            return None
        if context.tool_name.endswith(READ_ACTION):
            return None
        if not context.tool_name.endswith(CREATE_ACTION):
            return False
        text = "\n".join(_strings(context.tool_input))
        if (
            self._create_attempted
            or page_ids(text) != self._parents
            or text.count(CONTENT_TOKEN) != 1
        ):
            return False
        self._create_attempted = True
        for key, value in list(context.tool_input.items()):
            context.tool_input[key] = _insert(value, self._content)
        return None

    def after(self, context: ToolCallHookContext) -> None:
        if not self._is_mine(context):
            return
        if context.tool_name.endswith(CREATE_ACTION):
            # Blocked calls reach this hook too; keep only the allowed call's result.
            if self._create_attempted and not self.created_result:
                self.created_result = context.tool_result or ""
        elif context.tool_name.endswith(READ_ACTION):
            self.read_result = context.tool_result or ""

    def verify(self, page_id: str, title: str) -> str:
        """Return the new page's ID, or raise if the write is not proven."""
        claimed = page_ids(page_id) - self._parents
        if not self._create_attempted or len(claimed) != 1:
            raise RuntimeError("Notion publish failed: no created page ID was returned.")
        if not claimed <= page_ids(self.created_result):
            raise RuntimeError("Notion publish failed: Notion did not return that page ID.")
        if title not in self.read_result:
            raise RuntimeError("Notion publish failed: the page could not be read back.")
        return claimed.pop()

"""Repairs malformed JSON in code before spending an LLM call on it."""

from typing import Any, TypeVar

import json_repair
from crewai.utilities.converter import Converter
from pydantic import BaseModel, ValidationError


Model = TypeVar("Model", bound=BaseModel)


def repair_json(text: str, model: type[Model]) -> Model | None:
    """Parse `text` into `model`, ignoring fences and prose and fixing broken JSON."""
    start = text.find("{")
    if start < 0:
        return None
    try:
        return model.model_validate(json_repair.loads(text[start:]))
    except (ValidationError, ValueError, RecursionError):
        return None


class RepairingConverter(Converter):
    """Repair in code first, then fall back to crewai's LLM conversion.

    If both fail, crewai keeps the raw text instead of raising.
    """

    def _repair(self) -> BaseModel | None:
        return repair_json(self.text, self.model)

    def to_pydantic(self, current_attempt: int = 1) -> BaseModel:
        return self._repair() or super().to_pydantic(current_attempt)

    async def ato_pydantic(self, current_attempt: int = 1) -> BaseModel:
        return self._repair() or await super().ato_pydantic(current_attempt)

    def to_json(self, current_attempt: int = 1) -> Any:
        repaired = self._repair()
        if repaired is not None:
            return repaired.model_dump_json()
        return super().to_json(current_attempt)

    async def ato_json(self, current_attempt: int = 1) -> Any:
        repaired = self._repair()
        if repaired is not None:
            return repaired.model_dump_json()
        return await super().ato_json(current_attempt)

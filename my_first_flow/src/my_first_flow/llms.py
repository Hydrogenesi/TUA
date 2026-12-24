"""LLM configuration. Every agent gets an explicit model and a request timeout."""

import os

from crewai import LLM

REQUEST_TIMEOUT_SECONDS = 120


def build_llm(role: str) -> LLM:
    """Use `<ROLE>_MODEL` when set, else `MODEL`; never crewai's default model."""
    model = os.getenv(f"{role.upper()}_MODEL") or os.getenv("MODEL")
    if not model:
        raise RuntimeError("MODEL is not set. Copy .env.example to .env and set it.")
    return LLM(model=model, timeout=REQUEST_TIMEOUT_SECONDS)

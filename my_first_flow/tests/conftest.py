import os

# Before crewai is imported: tests make no network calls and send no traces.
os.environ["CREWAI_TRACING_ENABLED"] = "false"
os.environ["CREWAI_DISABLE_TELEMETRY"] = "true"
os.environ["OTEL_SDK_DISABLED"] = "true"

import pytest


@pytest.fixture(autouse=True)
def clean_env(monkeypatch, tmp_path):
    monkeypatch.setenv("CREWAI_STORAGE_DIR", str(tmp_path))
    monkeypatch.setenv("TAVILY_API_KEY", "offline")
    for name in ("MODEL", "RESEARCHER_MODEL", "WRITER_MODEL", "PUBLISHER_MODEL",
                 "NOTION_PARENT_PAGE_ID"):
        monkeypatch.delenv(name, raising=False)

# Research brief flow

Give it a topic. It searches the web, writes a short brief in which every statement cites a source, and saves the brief to Notion.

## Status

Built and tested offline with a stand-in model, search and Notion. **Not yet run live, evaluated or deployed.** Those steps need API keys and access to CrewAI AMP, which currently accepts new accounts by invitation only.

## How it works

| Step | Done by | What happens |
|---|---|---|
| `prepare` | Code | Rejects an empty topic |
| `research_and_write` | Researcher and writer agents | Searches with Tavily, records findings with exact quotes, then drafts the brief |
| `render` | Code | Numbers the citations and builds the Markdown |
| `publish` | Publisher agent, checked by code | Creates one Notion page, reads it back and returns its ID |

Code enforces these rules, whatever the model says:

- A finding is dropped unless its quote appears in text the search returned.
- A statement is dropped unless it cites a kept finding. This proves that a source is real, not that the sentence interprets it correctly; evaluation covers that.
- The source limit and date window always apply.
- Notion gets one page, under the configured parent only, with exactly the rendered brief. The flow raises if Notion doesn't return the page's ID or the page can't be read back.

## Inputs

| Input | Required | Default |
|---|---|---|
| `topic` | Yes | |
| `audience` | No | `general professional reader` |
| `focus_questions` | No | None |
| `recency_days` | No | `365` |
| `max_sources` | No | `6` (1 to 20) |

The flow returns `title`, `markdown`, `source_count`, `word_count`, `published` and `notion_page_id`.

## Decisions

| Question | Answer |
|---|---|
| Purpose | Research brief |
| Model | Claude Sonnet 5.6 for every agent, until a model comparison says otherwise |
| Web search | Tavily |
| App | Notion through CrewAI AMP: `notion/create_page_with_markdown` and `notion/get_page_markdown` |
| Test writes | Not decided. Nothing is written while `NOTION_PARENT_PAGE_ID` is empty. |

The two action names come from the catalog bundled with crewai 1.15.54. Check them against the live listing once Notion is connected.

## Set up and run

```bash
crewai install
```

```bash
cp .env.example .env
```

Fill in `.env`, then run the flow with `TEST_INPUTS`:

```bash
crewai run
```

Or with your own inputs:

```bash
uv run kickoff '{"topic": "Heat pumps in cold climates", "max_sources": 4}'
```

To use another provider, set `MODEL` and that provider's key, and add its extra, for example `uv add "crewai[google-genai]"`.

To save to Notion, connect Notion on CrewAI AMP's Integrations page, set `CREWAI_ENTERPRISE_ACTION_AUTH_TOKEN`, and set `NOTION_PARENT_PAGE_ID` to the page that briefs should go under.

## Test

The tests need no keys and no network:

```bash
uv run pytest
```

## Evaluate

```bash
crewai eval
```

The first evaluation writes `eval.jsonc`. Replace its criteria with these, and never loosen them to pass:

1. Each focus question is answered, or named as a limitation.
2. Every figure matches the quoted finding it cites, with the same meaning, period and place.
3. Disagreements between sources are stated rather than smoothed over.
4. The text suits the stated audience and explains technical terms.
5. The trace shows several different searches, including one for opposing evidence.
6. When publishing is on, the result has a `notion_page_id` that matches the page Notion created.

## Deploy

1. Sign in with `crewai login`, then check `crewai org current`.
2. Check the project with `crewai deploy validate`.
3. Create the deployment with `crewai deploy create --zip`. The `--zip` flag matters because this folder sits inside a larger Git repo. This uploads every value in `.env` as the deployment's environment variables.
4. Kick it off with `TEST_INPUTS`, and check the result and the Notion page.
5. Compare models with `crewai eval --models "<cheaper>,<stronger>"`, then set `RESEARCHER_MODEL`, `WRITER_MODEL` or `PUBLISHER_MODEL`.

To ship an update, run `crewai deploy push` from a copy of this folder outside the Git repo, including the full `.env`. Inside the repo, `push` sees the Git remote and doesn't upload your changes.

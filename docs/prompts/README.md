# Prompt templates

Structured prompts live next to the agents that invoke them:

| Concern | Location |
|---------|----------|
| Router JSON schema | `backend/app/agents/router.py` (`ROUTER_JSON_PROMPT`) |
| News sentiment JSON | `backend/app/agents/news.py` (`_sentiment_batch` system message) |
| Report extraction JSON | `backend/app/agents/reports.py` |
| Advisory synthesis JSON | `backend/app/agents/advisory.py` (`ADVISORY_SYSTEM`) |

Copy edits there — avoid duplicating prose in docs to prevent drift.

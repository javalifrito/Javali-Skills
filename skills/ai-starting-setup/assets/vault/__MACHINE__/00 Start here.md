# {{machine}}

Space for LLMs and scripts: raw inputs, curated output, logs, prompts and dashboards. The owner does not edit it by hand.

## Structure
- **01 inbox_raw**: what ingest scripts pull in (feeds, email digests), one folder per source.
- **02 curated**: what an LLM filtered from the raw inbox.
- **04 logs**: activity logs written by scripts (`ai-activity`).
- **05 prompts**: prompts the scripts use.
- **08 Dashboards**: generated overviews.
- `sources.json`: the sources the ingest script reads.

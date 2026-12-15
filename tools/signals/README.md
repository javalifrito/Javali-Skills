# Signals engine

Collect -> store (SQLite) -> pre-score in code -> AI lens (batched, optional) -> digest. Scripts do everything that needs no judgment (zero tokens); an AI "lens" scores only the items that survived the code filter. One stdlib-only file, Python 3.9+. Design: vault `Projects/04 Second Brain/10 Signals engine/02 Design.md`.

## Quick start

```
python3 tools/signals/signals_engine.py --config tools/signals/examples/finance.json collect --dry-run
python3 tools/signals/signals_engine.py --config my.json collect     # fetch, dedupe, cluster, pre-score
python3 tools/signals/signals_engine.py --config my.json judge       # only if judge.backend != none
python3 tools/signals/signals_engine.py --config my.json digest      # Markdown + JSON, marks items shown
python3 tools/signals/signals_engine.py --config my.json run|stats
```

One JSON line on stdout. Exit 0 ok, 1 some source or batch failed, 2 config problem, 4 another run holds the lock (`<db>.lock`, stale after 1 h). `--source NAME` limits `collect`/`run`; `--plugin FILE` loads extra collectors; `--dry-run` writes nothing.

## Config (JSON; relative paths resolve against the config file)

| Key | Meaning |
|---|---|
| `db` | SQLite path (required). Tables `items`, `judgments`, `runs`. |
| `log_file` | optional; one line per run |
| `sources[]` | `name`, `kind`, `enabled` (true), `weight` (0, added to pre-score), `tags` (first = section), `lang`, plus per kind: `rss`/`x` `url` / `bridge_url` (+`handle`, `{handle}` placeholder); `youtube` `channel_id`; `gnews` `queries`, `hl`, `gl`, `ceid`; `page` `url`, `link_pattern`; `email` `drop_dir` (`.eml`, processed to `done/`); `jsonl` `path` (lines with `title` + `url` or `source_id`) |
| `lens` | `name` (prompt = `lenses/<name>.md`, or `file`), `keywords`, `block` (regexes on title), `threshold` (1.0), `max_queue` (50), optional `labels` (allowed set), `client_profile` |
| `judge` | `backend` `none` / `anthropic` / `command` / `export` / `import`; `model` (`claude-haiku-5-5`), `batch_size` 25, `max_batches` 4, `daily_usd_cap` 1.0, `command` (string or list, prompt on stdin, JSON on stdout), `file` (export/import), `api_key_env` |
| `digest` | `min_score` (3), `hours` (72), `max_items` (30), `file` (optional Markdown copy) |

Pre-score = source weight + keyword hits (title 1.0, summary 0.5, max 4) + 1.5 x min(outlets-1, 3) + 0.5 if summary - age penalty (max 1.5). Blocked or below threshold = `skipped`; the top `max_queue` = `queued`.

`export`/`import`: `judge` writes the batch prompt to `judge.file` (+ `.map.json`); have any LLM write its JSON answer to `<file>.answer.json`; the next `judge` imports it. Costs are in `PRICES` at the top of the module; with `backend: none`, `digest` ranks queued items by pre-score.

## Python API (what the bot calls)

`load_config`, `connect`, `collect`, `pool`, `judge`, `digest`, `register`, `main`. `collect`/`judge` take an optional `ctx` (`fetch`, `post`, `now`) so tests never touch the network.

## Add a collector

```python
import signals_engine as se
def my_kind(src, ctx):                       # src = the source's config dict
    for row in fetch_rows(src["url"]):       # ctx["fetch"](url) returns bytes
        yield {"title": row.title, "url": row.link, "published": row.when}   # or source_id instead of url
se.register("my_kind", my_kind)              # or: --plugin my_collector.py
```

## Vendor into another project

Copy `signals_engine.py` (and the lens `.md` files you use) into the project and note the version (`__version__`) in a comment or CHANGELOG line. The javali-finance-bot keeps it as `00_app/signals_engine.py`. Tests: `tools/tests/test_signals_engine.py`.


## Changelog
- 0.2.0: sources fetched in parallel (`fetch_workers`, default 8, 1 = serial; 16 real feeds 20.1 s to 1.6 s), gzip on feed requests, SQLite WAL + 30 s busy timeout (a hub can read while the collector writes), index on `runs(step, at)`. Same store output as 0.1.0 (test proves it).

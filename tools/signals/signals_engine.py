#!/usr/bin/env python3
"""Signals engine: collect -> store -> pre-score in code -> AI lens -> digest.

One stdlib-only module (Python 3.9+) so any project can vendor it: copy this
file, note ``__version__``. Design: vault "Projects/04 Second Brain/10 Signals
engine/02 Design.md". Scripts do every step that needs no judgment (zero
tokens); an AI "lens" runs once per batch, only on items that survived the
code filter.

CLI (one JSON line on stdout; exit 0 ok, 1 some source/batch failed,
2 config problem, 4 another run holds the lock):
    python3 signals_engine.py --config cfg.json collect|judge|digest|run|stats
        [--dry-run] [--source NAME] [--plugin FILE]
"""
import argparse
import concurrent.futures as cf
import datetime as dt
import gzip
import hashlib
import html
import io
import json
import os
import re
import shlex
import sqlite3
import subprocess
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from email import policy
from email.parser import BytesParser
from email.utils import parsedate_to_datetime
from pathlib import Path

__version__ = "0.2.0"

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
TIMEOUT_S = 15
FETCH_WORKERS = 8  # parallel source fetches; set cfg['fetch_workers']=1 for serial
MAX_BYTES = 5 * 1024 * 1024
SUMMARY_CHARS = 1500
PROMPT_SUMMARY_CHARS = 300
CLUSTER_OVERLAP = 0.6
CLUSTER_WINDOW_H = 48
LOCK_STALE_S = 3600
LENS_DIR = Path(__file__).resolve().parent / "lenses"
ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
DEFAULT_MODEL = "claude-haiku-5-5"
# USD per million tokens (input, output). Easy to edit; unknown models use DEFAULT_PRICE.
PRICES = {"claude-haiku-5-5": (1.0, 5.0)}
DEFAULT_PRICE = (3.0, 15.0)
BACKENDS = ("none", "anthropic", "command", "export", "import")

# Ported from javali-finance-bot news.py / news_impact.py.
TRACKING = re.compile(r"^(utm_\w*|fbclid|gclid|mc_[a-z]+|ref|ref_src|cmpid|campaign|xtor|igshid|at_\w+|mod|_hs\w+)$", re.I)
PRESS_RELEASES = re.compile(r"chainwire|newswire|globe ?newswire|accesswire|business ?wire|pr ?news|press release|"
                            r"newsfile|blockchainwire", re.I)
STOPWORDS = set("a an the of to in on at for and or is are as by with from el la los las un una de del en y o que "
                "por con para al se su sus es ha han".split())
TAGS = re.compile(r"<[^>]+>")


class ConfigError(Exception):
    pass


# ---------- small helpers ----------

def clean_url(url):
    """The URL without tracking query parameters (utm_*, fbclid...)."""
    parts = urllib.parse.urlsplit((url or "").strip())
    query = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True) if not TRACKING.match(k)]
    return urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(query)))


def plain_text(markup):
    """HTML or text to one line: tags dropped, entities decoded, spaces collapsed."""
    return re.sub(r"\s+", " ", html.unescape(TAGS.sub(" ", markup or ""))).strip()


def fold(text):
    """Lowercase and strip accents, so 'Inflación' matches 'inflacion'."""
    text = unicodedata.normalize("NFKD", str(text or "").lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def tokens(text):
    return {w for w in re.findall(r"[a-z0-9$%.]{2,}", fold(text)) if w not in STOPWORDS}


def parse_date(text):
    """RFC 822 or ISO-8601 (or 'YYYY-MM-DD HH:MM:SS') to an aware UTC datetime, else None."""
    text = (text or "").strip()
    if not text:
        return None
    d = None
    try:
        d = parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError):
        pass
    if d is None:
        try:
            d = dt.datetime.fromisoformat(re.sub(r"Z$", "+00:00", text).replace(" ", "T", 1))
        except ValueError:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return d.astimezone(dt.timezone.utc)


def iso(d):
    return d.astimezone(dt.timezone.utc).isoformat(timespec="seconds")


def utcnow():
    return dt.datetime.now(dt.timezone.utc)


def atomic_write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(str(tmp), str(path))


def http_get(url, timeout=TIMEOUT_S):
    """GET with gzip: feeds shrink about 4x on the wire. The size cap applies to the decompressed text."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # nosec: public sources
        data = resp.read(MAX_BYTES)
        if (resp.headers.get("Content-Encoding") or "").lower() == "gzip":
            data = gzip.GzipFile(fileobj=io.BytesIO(data)).read(MAX_BYTES)
        return data


def http_post(url, headers, body, timeout=120):
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # nosec: fixed API host
        return resp.read()


def _ctx(ctx):
    c = {"fetch": http_get, "post": http_post, "now": None, "logs": []}
    c.update(ctx or {})
    c["now"] = c["now"] or utcnow()
    c.setdefault("log", c["logs"].append)
    return c


# ---------- config ----------

def load_config(path_or_dict):
    """Validate and normalise a config (dict or JSON file path). Raises ConfigError.
    Relative paths in the file resolve against the config file's folder."""
    base = Path.cwd()
    if isinstance(path_or_dict, dict):
        cfg = json.loads(json.dumps(path_or_dict))
    else:
        p = Path(path_or_dict).expanduser()
        try:
            cfg = json.loads(p.read_text(encoding="utf-8"))
        except OSError as e:
            raise ConfigError("cannot read config: {}".format(e))
        except ValueError as e:
            raise ConfigError("config is not valid JSON: {}".format(e))
        base = p.resolve().parent
    if not isinstance(cfg, dict):
        raise ConfigError("config must be a JSON object")
    cfg["_base"] = str(base)

    def rel(v):
        return v if (not v or v == ":memory:" or os.path.isabs(v)) else str(base / v)

    if not cfg.get("db"):
        raise ConfigError("'db' (SQLite path) is required")
    cfg["db"] = rel(cfg["db"])
    cfg["log_file"] = rel(cfg.get("log_file", ""))
    srcs = cfg.get("sources")
    if not isinstance(srcs, list):
        raise ConfigError("'sources' must be a list")
    names = set()
    for s in srcs:
        if not isinstance(s, dict) or not s.get("name") or not s.get("kind"):
            raise ConfigError("every source needs 'name' and 'kind'")
        if s["name"] in names:
            raise ConfigError("duplicate source name: {}".format(s["name"]))
        names.add(s["name"])
        for k in ("path", "drop_dir"):
            if s.get(k):
                s[k] = rel(s[k])
        for k in ("tags",):
            if not isinstance(s.get(k, []), list):
                raise ConfigError("source '{}': {} must be a list".format(s["name"], k))
        s.setdefault("enabled", True)
        try:
            s["weight"] = float(s.get("weight", 0))
        except (TypeError, ValueError):
            raise ConfigError("source '{}': weight must be a number".format(s["name"]))
    lens = cfg.setdefault("lens", {})
    lens.setdefault("name", "finance-relevance")
    lens.setdefault("keywords", [])
    lens.setdefault("block", [])
    lens.setdefault("threshold", 1.0)
    lens.setdefault("max_queue", 50)
    if lens.get("file"):
        lens["file"] = rel(lens["file"])
    for pat in lens["block"]:
        try:
            re.compile(pat)
        except re.error as e:
            raise ConfigError("bad block regex {!r}: {}".format(pat, e))
    j = cfg.setdefault("judge", {})
    j.setdefault("backend", "none")
    j.setdefault("model", DEFAULT_MODEL)
    j.setdefault("batch_size", 25)
    j.setdefault("max_batches", 4)
    j.setdefault("daily_usd_cap", 1.0)
    if j["backend"] not in BACKENDS:
        raise ConfigError("judge.backend must be one of {}".format(", ".join(BACKENDS)))
    if j["backend"] == "command" and not j.get("command"):
        raise ConfigError("judge.command is required for the command backend")
    if j["backend"] in ("export", "import"):
        j["file"] = rel(j.get("file") or str(Path(cfg["db"]).with_name("judge-batch.md")))
    if int(j["batch_size"]) < 1:
        raise ConfigError("judge.batch_size must be >= 1")
    d = cfg.setdefault("digest", {})
    d.setdefault("min_score", 3)
    d.setdefault("hours", 72)
    d.setdefault("max_items", 30)
    d["file"] = rel(d.get("file", ""))
    return cfg


# ---------- store ----------

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
  id TEXT PRIMARY KEY, source TEXT, kind TEXT, source_id TEXT, url TEXT, title TEXT, summary TEXT,
  author TEXT, lang TEXT, published_at TEXT, fetched_at TEXT, tags TEXT, cluster TEXT,
  cluster_size INTEGER DEFAULT 1, pre_score REAL DEFAULT 0, status TEXT DEFAULT 'new');
CREATE INDEX IF NOT EXISTS items_status ON items(status);
CREATE INDEX IF NOT EXISTS items_pub ON items(published_at);
CREATE INDEX IF NOT EXISTS items_cluster ON items(cluster);
CREATE TABLE IF NOT EXISTS judgments (
  item_id TEXT, lens TEXT, score INTEGER, reason TEXT, labels TEXT, model TEXT, judged_at TEXT,
  PRIMARY KEY (item_id, lens));
CREATE TABLE IF NOT EXISTS runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, step TEXT, source TEXT, fetched INTEGER, new INTEGER,
  errors INTEGER, ms INTEGER, cost_usd REAL DEFAULT 0);
CREATE INDEX IF NOT EXISTS runs_step_at ON runs(step, at);
"""


def connect(db_path):
    """Open (and create, idempotently) the SQLite store."""
    if db_path != ":memory:":
        Path(db_path).expanduser().parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=30)
    conn.row_factory = sqlite3.Row
    if db_path != ":memory:":  # a reader (hub, bot) never blocks the collector and the reverse
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
    conn.executescript(SCHEMA)
    conn.commit()
    return conn


def _log_run(conn, cfg, now, step, source, fetched, new, errors, ms, cost=0.0):
    conn.execute("INSERT INTO runs (at, step, source, fetched, new, errors, ms, cost_usd) VALUES (?,?,?,?,?,?,?,?)",
                 (iso(now), step, source, fetched, new, errors, ms, cost))
    if cfg.get("log_file"):
        line = "{} · {} · {} · fetched {} · new {} · errors {} · {} ms · ${:.4f}\n".format(
            iso(now), step, source, fetched, new, errors, ms, cost)
        try:
            Path(cfg["log_file"]).parent.mkdir(parents=True, exist_ok=True)
            with open(cfg["log_file"], "a", encoding="utf-8") as fh:
                fh.write(line)
        except OSError:
            pass


# ---------- feed parsing and collectors ----------

REGISTRY = {}


def register(kind, fn):
    """Register a collector: fn(source_cfg, ctx) -> iterable of item dicts
    (title + url or source_id; optional summary, author, published, lang)."""
    REGISTRY[kind] = fn


def _local(tag):
    return tag.rsplit("}", 1)[-1] if isinstance(tag, str) else ""


def _kids(el, name):
    return [c for c in el if _local(c.tag) == name]


def _text(el, name):
    k = _kids(el, name)
    return (k[0].text or "").strip() if k else ""


def feed_summary(raw_list, title):
    """First description/content that adds something beyond the title, as plain text."""
    for raw in raw_list:
        text = plain_text(raw)
        if len(text) >= 30 and not fold(text).startswith(fold(title)[:40]):
            return text[:SUMMARY_CHARS]
    return ""


def parse_feed(xml_bytes):
    """RSS 2.0 or Atom (incl. YouTube) to a list of item dicts."""
    root = ET.fromstring(xml_bytes)
    out = []
    if _local(root.tag) == "feed":  # Atom
        feed_title = _text(root, "title")
        for e in _kids(root, "entry"):
            links = _kids(e, "link")
            alt = [l for l in links if l.get("rel", "alternate") == "alternate"] or links
            url = alt[0].get("href", "") if alt else ""
            title = plain_text(_text(e, "title"))
            vid = next((c.text for c in e.iter() if _local(c.tag) == "videoId"), "") or ""
            media = next((c.text for c in e.iter() if _local(c.tag) == "description"), "") or ""
            author = ""
            for a in _kids(e, "author"):
                author = _text(a, "name")
            out.append({"source_id": vid.strip() or _text(e, "id") or url, "title": title, "url": url,
                        "author": author or feed_title,
                        "published": _text(e, "published") or _text(e, "updated"),
                        "summary": feed_summary([media, _text(e, "summary"), _text(e, "content")], title)})
    else:  # RSS 2.0
        chan = next(iter(_kids(root, "channel")), None)
        if chan is None:
            raise ValueError("not an RSS or Atom feed")
        feed_title = _text(chan, "title")
        for e in _kids(chan, "item"):
            title = plain_text(_text(e, "title"))
            url = _text(e, "link")
            outlet = _text(e, "source")  # Google News names the outlet here
            out.append({"source_id": _text(e, "guid") or url or title, "title": title, "url": url,
                        "author": outlet or _text(e, "creator") or _text(e, "author") or feed_title,
                        "published": _text(e, "pubDate") or _text(e, "date"),
                        "summary": feed_summary([_text(e, "encoded"), _text(e, "description")], title)})
    return [i for i in out if i["title"] and i["source_id"]]


def _rss(src, ctx):
    if not src.get("url"):
        raise ConfigError("source '{}': url required".format(src["name"]))
    return parse_feed(ctx["fetch"](src["url"]))


def _youtube(src, ctx):
    if not src.get("channel_id"):
        raise ConfigError("source '{}': channel_id required".format(src["name"]))
    items = parse_feed(ctx["fetch"]("https://www.youtube.com/feeds/videos.xml?channel_id={}".format(src["channel_id"])))
    for it in items:
        it["author"] = it["author"] or src.get("name", "")
    return items


def gnews_url(query, hl="en-US", gl="US", ceid=None):
    ceid = ceid or "{}:{}".format(gl, hl.split("-")[0])
    return "https://news.google.com/rss/search?q={}&hl={}&gl={}&ceid={}".format(
        urllib.parse.quote(query), hl, gl, urllib.parse.quote(ceid))


def _gnews(src, ctx):
    items, errors = [], []
    for q in src.get("queries") or []:
        try:
            items += parse_feed(ctx["fetch"](gnews_url(q, src.get("hl", "en-US"), src.get("gl", "US"), src.get("ceid"))))
        except Exception as e:  # noqa: BLE001 - one bad query must not sink the others
            errors.append("{}: {}".format(q, type(e).__name__))
    if errors and not items:
        raise RuntimeError("; ".join(errors))
    for err in errors:
        ctx["log"]("gnews {} partial failure {}".format(src["name"], err))
    for it in items:  # Google News titles end with " - <Outlet>": keep the outlet as author, the title clean
        title, sep, outlet = (it.get("title") or "").rpartition(" - ")
        if sep and title and outlet and len(outlet) <= 60:
            it["title"], it["author"] = title, it.get("author") or outlet
    return items


def _page(src, ctx):
    url, pat = src.get("url"), src.get("link_pattern")
    if not url or not pat:
        raise ConfigError("source '{}': url and link_pattern required".format(src["name"]))
    page = ctx["fetch"](url).decode("utf-8", "replace")
    seen, out = set(), []
    for m in re.finditer(r"<a\s[^>]*?href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", page, re.S | re.I):
        link = urllib.parse.urljoin(url, html.unescape(m.group(1)))
        title = plain_text(m.group(2))
        if len(title) >= 8 and link not in seen and re.search(pat, link):
            seen.add(link)
            out.append({"source_id": link, "title": title, "url": link})
    return out


def _x(src, ctx):
    bridge = src.get("bridge_url")
    if not bridge:
        ctx["log"]("x source '{}' skipped: no bridge_url (X has no free API)".format(src["name"]))
        ctx.setdefault("skipped_sources", []).append(src["name"])
        return []
    return parse_feed(ctx["fetch"](bridge.replace("{handle}", src.get("handle", ""))))


def _email(src, ctx):
    d = Path(src.get("drop_dir") or "")
    if not src.get("drop_dir") or not d.is_dir():
        raise ConfigError("source '{}': drop_dir not found".format(src["name"]))
    out = []
    for f in sorted(d.glob("*.eml")):
        msg = BytesParser(policy=policy.default).parse(f.open("rb"))
        body = msg.get_body(preferencelist=("plain", "html"))
        try:
            text = body.get_content() if body is not None else ""
        except Exception:  # noqa: BLE001 - odd charsets
            text = ""
        out.append({"source_id": (msg["message-id"] or f.name).strip(), "title": plain_text(str(msg["subject"] or "")),
                    "url": "", "author": plain_text(str(msg["from"] or "")), "published": str(msg["date"] or ""),
                    "summary": plain_text(text)[:SUMMARY_CHARS], "_file": str(f)})
    return [i for i in out if i["title"]]


def _jsonl(src, ctx):
    p = Path(src.get("path") or "")
    if not src.get("path") or not p.is_file():
        raise ConfigError("source '{}': path not found".format(src["name"]))
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r, dict) and r.get("title") and (r.get("url") or r.get("source_id")):
            out.append(r)
    return out


for _k, _f in (("rss", _rss), ("youtube", _youtube), ("gnews", _gnews), ("page", _page), ("x", _x),
               ("email", _email), ("jsonl", _jsonl)):
    register(_k, _f)


# ---------- collect ----------

def _normalise(src, raw, now):
    """Collector output to a store row (None if unusable)."""
    title = plain_text(raw.get("title", ""))
    url = clean_url(raw.get("url", "")) if raw.get("url") else ""
    sid = str(raw.get("source_id") or url or "")
    if not title or not (url or sid):
        return None
    author = plain_text(raw.get("author") or "")
    if PRESS_RELEASES.search(author) or PRESS_RELEASES.search(urllib.parse.urlsplit(url).netloc):
        return None  # paid wires
    pub = raw.get("published")
    pub = pub if isinstance(pub, dt.datetime) else parse_date(str(pub or ""))
    pub = min(pub, now) if pub else now
    key = url or "{}:{}".format(src["kind"], sid)
    return {"id": hashlib.sha256(key.encode("utf-8")).hexdigest()[:16], "source": src["name"], "kind": src["kind"],
            "source_id": sid, "url": url, "title": title, "summary": plain_text(raw.get("summary") or "")[:SUMMARY_CHARS],
            "author": author, "lang": raw.get("lang") or src.get("lang", ""), "published_at": iso(pub),
            "fetched_at": iso(now), "tags": json.dumps(src.get("tags", []), ensure_ascii=False)}


def _update_cluster_size(conn, cluster):
    n = conn.execute("SELECT COUNT(DISTINCT COALESCE(NULLIF(author,''), source)) FROM items WHERE cluster=?",
                     (cluster,)).fetchone()[0]
    conn.execute("UPDATE items SET cluster_size=? WHERE cluster=?", (n, cluster))


def _keyword_res(keywords):
    return [re.compile(r"(?<![a-z0-9])" + re.escape(fold(k)) + r"(?![a-z0-9])") for k in keywords if str(k).strip()]


def pre_score(row, lens, source_weight, now, kw_res=None):
    """Code score per design §4: weight + keyword hits + cluster bonus + summary bonus - age penalty."""
    kw_res = kw_res if kw_res is not None else _keyword_res(lens.get("keywords", []))
    title, body = fold(row["title"]), fold(row["summary"])
    hits = 0.0
    for r in kw_res:
        if r.search(title):
            hits += 1.0
        elif r.search(body):
            hits += 0.5
    pub = parse_date(row["published_at"]) or now
    age_h = max(0.0, (now - pub).total_seconds() / 3600.0)
    return round(source_weight + min(hits, 4.0) + 1.5 * min(max(row["cluster_size"] - 1, 0), 3)
                 + (0.5 if row["summary"] else 0.0) - min(age_h / 24.0, 3.0) * 0.5, 2)


def _rescore(conn, cfg, now):
    lens = cfg["lens"]
    kw_res = _keyword_res(lens["keywords"])
    blocks = [re.compile(b, re.I) for b in lens["block"]]
    weights = {s["name"]: s["weight"] for s in cfg["sources"]}
    cand = []
    for r in conn.execute("SELECT * FROM items WHERE status IN ('new','queued')").fetchall():
        score = pre_score(r, lens, weights.get(r["source"], 0.0), now, kw_res)
        if r["status"] == "queued":
            conn.execute("UPDATE items SET pre_score=? WHERE id=?", (score, r["id"]))
        elif any(b.search(r["title"]) for b in blocks) or score < float(lens["threshold"]):
            conn.execute("UPDATE items SET pre_score=?, status='skipped' WHERE id=?", (score, r["id"]))
        else:
            cand.append((score, r["id"], r["published_at"]))
    cand.sort(reverse=True)
    for i, (score, iid, pub) in enumerate(cand):
        stale = pub < iso(now - dt.timedelta(hours=CLUSTER_WINDOW_H))
        status = "queued" if i < int(lens["max_queue"]) else ("skipped" if stale else "new")
        conn.execute("UPDATE items SET pre_score=?, status=? WHERE id=?", (score, status, iid))


def _run_collector(src, ctx):
    fn = REGISTRY.get(src["kind"])
    if fn is None:
        raise ConfigError("no collector for kind '{}'".format(src["kind"]))
    return list(fn(src, ctx) or [])


def _fetch_all(srcs, ctx, workers):
    """Run every source's collector (network wait) in parallel; results come back by source name as (items, error).
    Storing stays sequential and in config order, so output is identical to a serial run. workers=1 is the old serial
    behaviour. Measured on 16 real feeds: 20.1 s serial, 1.6 s with 8 workers."""
    def one(src):
        try:
            return _run_collector(src, ctx), None
        except Exception as e:  # noqa: BLE001 - reported per source by the caller
            return [], e
    if workers <= 1 or len(srcs) <= 1:
        return {s["name"]: one(s) for s in srcs}
    with cf.ThreadPoolExecutor(max_workers=min(workers, len(srcs))) as ex:
        return dict(zip((s["name"] for s in srcs), ex.map(one, srcs)))


def collect(conn, cfg, only_source=None, dry_run=False, ctx=None):
    """Run every enabled source's collector, store new items, cluster, pre-score, queue.
    Returns {"sources": [...], "fetched", "new", "errors", "skipped_sources", "notes"}."""
    ctx = _ctx(ctx)
    ctx["dry_run"] = dry_run
    now = ctx["now"]
    srcs = [s for s in cfg["sources"] if s["enabled"] and (not only_source or s["name"] == only_source)]
    if only_source and not srcs:
        raise ConfigError("unknown or disabled source: {}".format(only_source))
    window = iso(now - dt.timedelta(hours=CLUSTER_WINDOW_H * 2))
    recent = [{"id": r["id"], "cluster": r["cluster"], "tok": tokens(r["title"]), "pub": parse_date(r["published_at"])}
              for r in conn.execute("SELECT id, cluster, title, published_at FROM items WHERE published_at >= ?", (window,))]
    summary = {"sources": [], "fetched": 0, "new": 0, "errors": 0}
    fetched_all = _fetch_all(srcs, ctx, int(cfg.get("fetch_workers", FETCH_WORKERS)))
    for src in srcs:
        t0 = time.time()
        res = {"source": src["name"], "kind": src["kind"], "fetched": 0, "new": 0, "error": ""}
        done_files, touched = [], set()
        try:
            raws, err = fetched_all[src["name"]]
            if err is not None:
                raise err
            for raw in raws:
                row = _normalise(src, raw, now)
                if row is None:
                    continue
                res["fetched"] += 1
                if conn.execute("SELECT 1 FROM items WHERE id=?", (row["id"],)).fetchone():
                    if raw.get("_file"):
                        done_files.append(raw["_file"])
                    continue
                tok, pub = tokens(row["title"]), parse_date(row["published_at"])
                row["cluster"] = row["id"]
                if tok:
                    for r in recent:
                        if (r["tok"] and abs((r["pub"] - pub).total_seconds()) <= CLUSTER_WINDOW_H * 3600
                                and len(tok & r["tok"]) / float(min(len(tok), len(r["tok"]))) >= CLUSTER_OVERLAP):
                            row["cluster"] = r["cluster"]
                            break
                recent.append({"id": row["id"], "cluster": row["cluster"], "tok": tok, "pub": pub})
                conn.execute("INSERT INTO items (id, source, kind, source_id, url, title, summary, author, lang, "
                             "published_at, fetched_at, tags, cluster, status) VALUES (:id,:source,:kind,:source_id,:url,"
                             ":title,:summary,:author,:lang,:published_at,:fetched_at,:tags,:cluster,'new')", row)
                touched.add(row["cluster"])
                res["new"] += 1
                if raw.get("_file"):
                    done_files.append(raw["_file"])
            for c in touched:
                _update_cluster_size(conn, c)
            if not dry_run:
                for f in done_files:  # processed mail goes to done/, never deleted
                    p = Path(f)
                    (p.parent / "done").mkdir(exist_ok=True)
                    os.replace(str(p), str(p.parent / "done" / p.name))
        except Exception as e:  # noqa: BLE001 - a failed source is logged and skipped
            res["error"] = "{}: {}".format(type(e).__name__, e)
            summary["errors"] += 1
        summary["fetched"] += res["fetched"]
        summary["new"] += res["new"]
        summary["sources"].append(res)
        _log_run(conn, cfg, now, "collect", src["name"], res["fetched"], res["new"], 1 if res["error"] else 0,
                 int((time.time() - t0) * 1000))
    _rescore(conn, cfg, now)
    summary["skipped_sources"] = ctx.get("skipped_sources", [])
    summary["notes"] = ctx["logs"]
    if dry_run:
        conn.rollback()
    else:
        conn.commit()
    return summary


# ---------- read ----------

def _item_dict(r):
    d = dict(r)
    try:
        d["tags"] = json.loads(d.get("tags") or "[]")
    except ValueError:
        d["tags"] = []
    return d


def pool(conn, hours=24, min_pre_score=None, statuses=None):
    """Items published in the last `hours`, newest first, each with its judgments (list)."""
    cutoff = iso(utcnow() - dt.timedelta(hours=hours))
    sql, args = "SELECT * FROM items WHERE published_at >= ?", [cutoff]
    if min_pre_score is not None:
        sql += " AND pre_score >= ?"
        args.append(min_pre_score)
    if statuses:
        sql += " AND status IN ({})".format(",".join("?" * len(statuses)))
        args += list(statuses)
    out = []
    for r in conn.execute(sql + " ORDER BY published_at DESC", args).fetchall():
        d = _item_dict(r)
        d["judgments"] = [{"lens": j["lens"], "score": j["score"], "reason": j["reason"],
                           "labels": json.loads(j["labels"] or "[]")}
                          for j in conn.execute("SELECT * FROM judgments WHERE item_id=?", (d["id"],))]
        out.append(d)
    return out


# ---------- judge ----------

def lens_prompt(cfg):
    lens = cfg["lens"]
    path = Path(lens["file"]) if lens.get("file") else LENS_DIR / "{}.md".format(lens["name"])
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        raise ConfigError("lens prompt not found: {}".format(path))
    return text.replace("{client_profile}", str(lens.get("client_profile", "")))


def build_user_prompt(cfg, batch):
    rows = [{"i": n, "title": r["title"], "source": r["author"] or r["source"], "date": r["published_at"][:16],
             "summary": r["summary"][:PROMPT_SUMMARY_CHARS]} for n, r in enumerate(batch, 1)]
    kw = ", ".join(str(k) for k in cfg["lens"]["keywords"])
    return ("Watchlist keywords: {}\n\nScore these {} items.\nReply with JSON only: "
            '[{{"i": 1, "score": 0, "reason": "...", "labels": ["..."]}}]\n\n{}'.format(
                kw or "(none)", len(rows), json.dumps(rows, ensure_ascii=False)))


def parse_answer(text, n, allowed_labels=None):
    """Model text to {i: (score, reason, labels)}. Raises ValueError when nothing usable."""
    m = re.search(r"\[.*\]", text or "", re.S)
    if not m:
        raise ValueError("no JSON array")
    data = json.loads(m.group(0))
    out = {}
    for r in data if isinstance(data, list) else []:
        try:
            i, score = int(r["i"]), int(round(float(r["score"])))
        except (KeyError, TypeError, ValueError):
            continue
        if not 1 <= i <= n:
            continue
        labels = [str(l).lower() for l in (r.get("labels") or []) if isinstance(l, str)]
        if allowed_labels:
            labels = [l for l in labels if l in allowed_labels]
        reason = " ".join(str(r.get("reason", "")).split()[:20])
        out[i] = (max(0, min(5, score)), reason, labels[:4])
    if not out:
        raise ValueError("no valid rows")
    return out


def _call_backend(cfg, system, user, ctx):
    """Returns (text, input_tokens, output_tokens)."""
    j = cfg["judge"]
    if j["backend"] == "command":
        cmd = j["command"] if isinstance(j["command"], list) else shlex.split(j["command"])
        p = subprocess.run(cmd, input=system + "\n\n" + user, capture_output=True, text=True,
                           timeout=int(j.get("timeout", 300)))
        if p.returncode != 0:
            raise RuntimeError("command exited {}".format(p.returncode))
        return p.stdout, 0, 0
    key = os.environ.get(j.get("api_key_env", "ANTHROPIC_API_KEY"), "")
    if not key:
        raise ConfigError("missing API key in env {}".format(j.get("api_key_env", "ANTHROPIC_API_KEY")))
    body = json.dumps({"model": j["model"], "max_tokens": int(j.get("max_tokens", 2048)), "system": system,
                       "messages": [{"role": "user", "content": user}]}).encode("utf-8")
    raw = ctx["post"](ANTHROPIC_URL, {"x-api-key": key, "anthropic-version": "2023-06-01",
                                      "content-type": "application/json"}, body)
    resp = json.loads(raw)
    text = "".join(b.get("text", "") for b in resp.get("content", []) if b.get("type") == "text")
    u = resp.get("usage", {})
    return text, int(u.get("input_tokens", 0)), int(u.get("output_tokens", 0))


def cost_usd(model, in_tok, out_tok):
    pin, pout = PRICES.get(model, DEFAULT_PRICE)
    return (in_tok * pin + out_tok * pout) / 1e6


def spent_today(conn, now):
    return conn.execute("SELECT COALESCE(SUM(cost_usd),0) FROM runs WHERE step='judge' AND at >= ?",
                        (iso(now)[:10],)).fetchone()[0]


def _apply(conn, cfg, ids, answer, now):
    lens, model = cfg["lens"]["name"], cfg["judge"]["model"]
    for i, (score, reason, labels) in answer.items():
        conn.execute("INSERT OR REPLACE INTO judgments VALUES (?,?,?,?,?,?,?)",
                     (ids[i - 1], lens, score, reason, json.dumps(labels), model, iso(now)))
        conn.execute("UPDATE items SET status='judged' WHERE id=?", (ids[i - 1],))
    return len(answer)


def _queued(conn, cfg, limit):
    return conn.execute("SELECT * FROM items WHERE status='queued' AND id NOT IN "
                        "(SELECT item_id FROM judgments WHERE lens=?) ORDER BY pre_score DESC, published_at DESC LIMIT ?",
                        (cfg["lens"]["name"], limit)).fetchall()


def judge(conn, cfg, dry_run=False, ctx=None):
    """Judge queued items in lens batches. Returns {"judged", "batches", "cost_usd", "queued_left", "errors", "stopped"}."""
    ctx = _ctx(ctx)
    now, j = ctx["now"], cfg["judge"]
    res = {"backend": j["backend"], "judged": 0, "batches": 0, "cost_usd": 0.0, "errors": [], "stopped": ""}
    if j["backend"] == "none":
        res["stopped"] = "backend none"
        return res
    system = lens_prompt(cfg)
    size, labels = int(j["batch_size"]), cfg["lens"].get("labels")
    fpath = Path(j["file"]) if j.get("file") else None
    if fpath and (fpath.with_name(fpath.name + ".answer.json")).exists():  # import a pending answer first
        ans_p, map_p = fpath.with_name(fpath.name + ".answer.json"), fpath.with_name(fpath.name + ".map.json")
        try:
            ids = json.loads(map_p.read_text(encoding="utf-8"))["ids"]
            n = _apply(conn, cfg, ids, parse_answer(ans_p.read_text(encoding="utf-8"), len(ids), labels), now)
            res["judged"] += n
            if not dry_run:
                os.replace(str(ans_p), str(ans_p.with_name(fpath.name + ".answer.done.json")))
        except (OSError, ValueError, KeyError) as e:
            res["errors"].append("import: {}".format(e))
    if j["backend"] == "import":
        res["stopped"] = "import only"
    elif j["backend"] == "export":
        rows = _queued(conn, cfg, size)
        if rows and not res["errors"]:
            ids = [r["id"] for r in rows]
            if not dry_run:
                atomic_write(fpath, system + "\n\n---\n\n" + build_user_prompt(cfg, rows) + "\n\nWrite your JSON answer to "
                             + str(fpath) + ".answer.json\n")
                atomic_write(fpath.with_name(fpath.name + ".map.json"), json.dumps({"ids": ids}))
            res["exported"], res["batches"] = len(ids), 1
        res["stopped"] = "exported"
    else:
        cap = j.get("daily_usd_cap")
        for _ in range(int(j["max_batches"])):
            if cap is not None and spent_today(conn, now) >= float(cap):
                res["stopped"] = "daily cap"
                break
            rows = _queued(conn, cfg, size)
            if not rows:
                break
            user, ids, answer, cost = build_user_prompt(cfg, rows), [r["id"] for r in rows], None, 0.0
            for attempt in (1, 2):  # invalid JSON: one retry
                try:
                    text, tin, tout = _call_backend(cfg, system, user, ctx)
                    cost += cost_usd(j["model"], tin, tout)
                    answer = parse_answer(text, len(ids), labels)
                    break
                except ConfigError:
                    raise
                except Exception as e:  # noqa: BLE001 - bad JSON, HTTP or command failure: retry once
                    err = "{}: {}".format(type(e).__name__, e)
            res["batches"] += 1
            res["cost_usd"] += cost
            n = _apply(conn, cfg, ids, answer, now) if answer else 0
            res["judged"] += n
            _log_run(conn, cfg, now, "judge", cfg["lens"]["name"], len(ids), n, 0 if answer else 1, 0, cost)
            if not answer:
                res["errors"].append("batch failed ({}); items stay queued".format(err))
                break
            if not dry_run:
                conn.commit()
    res["queued_left"] = len(_queued(conn, cfg, 10 ** 6))
    res["cost_usd"] = round(res["cost_usd"], 6)
    conn.rollback() if dry_run else conn.commit()
    return res


# ---------- digest ----------

def digest(conn, cfg, mark_shown=True):
    """Judged items with score >= min_score not shown yet, best first, grouped by first label.
    With backend 'none' it falls back to queued items ranked by pre_score."""
    d, lens, now = cfg["digest"], cfg["lens"]["name"], utcnow()
    cutoff = iso(now - dt.timedelta(hours=float(d["hours"])))
    if cfg["judge"]["backend"] == "none":
        rows = conn.execute("SELECT *, CAST(pre_score AS INTEGER) AS score, '' AS reason, '[]' AS labels FROM items "
                            "WHERE status='queued' AND pre_score >= ? AND published_at >= ? "
                            "ORDER BY pre_score DESC, published_at DESC LIMIT ?",
                            (d["min_score"], cutoff, int(d["max_items"]))).fetchall()
    else:
        rows = conn.execute("SELECT i.*, j.score, j.reason, j.labels FROM items i JOIN judgments j ON j.item_id=i.id "
                            "WHERE j.lens=? AND i.status='judged' AND j.score >= ? AND i.published_at >= ? "
                            "ORDER BY j.score DESC, i.published_at DESC LIMIT ?",
                            (lens, d["min_score"], cutoff, int(d["max_items"]))).fetchall()
    items, seen_clusters, cluster_ids = [], set(), []
    for r in rows:
        if r["cluster"] in seen_clusters:  # one line per story; the rest of the cluster is marked shown with it
            cluster_ids.append(r["id"])
            continue
        seen_clusters.add(r["cluster"])
        labels = json.loads(r["labels"] or "[]")
        items.append({"id": r["id"], "title": r["title"], "url": r["url"], "source": r["author"] or r["source"],
                      "published_at": r["published_at"], "score": r["score"], "reason": r["reason"], "labels": labels})
    groups = {}
    for it in items:
        groups.setdefault(it["labels"][0] if it["labels"] else "other", []).append(it)
    lines = ["# Signals digest {}".format(iso(now)[:16].replace("T", " ")), ""]
    if not items:
        lines.append("Nothing above the bar.")
    for label, its in groups.items():
        lines += ["## {}".format(label), ""]
        for it in its:
            title = "[{}]({})".format(it["title"], it["url"]) if it["url"] else it["title"]
            lines.append("- **{}** {} · {} · {}{}".format(it["score"], title, it["source"], it["published_at"][11:16],
                                                           " — " + it["reason"] if it["reason"] else ""))
        lines.append("")
    markdown = "\n".join(lines)
    if mark_shown and items:
        conn.executemany("UPDATE items SET status='shown' WHERE id=?", [(i["id"],) for i in items] + [(c,) for c in cluster_ids])
        conn.commit()
        if d.get("file"):
            atomic_write(d["file"], markdown)
    return {"markdown": markdown, "items": items}


def stats(conn):
    by = {r[0]: r[1] for r in conn.execute("SELECT status, COUNT(*) FROM items GROUP BY status")}
    last = [dict(r) for r in conn.execute("SELECT at, step, source, fetched, new, errors, cost_usd FROM runs "
                                          "ORDER BY id DESC LIMIT 5")]
    return {"items": by, "judgments": conn.execute("SELECT COUNT(*) FROM judgments").fetchone()[0],
            "spent_today_usd": round(spent_today(conn, utcnow()), 6), "last_runs": last}


# ---------- CLI ----------

def acquire_lock(path, now_ts=None):
    now_ts = now_ts or time.time()
    path = Path(path)
    if path.exists():
        try:
            if now_ts - path.stat().st_mtime < LOCK_STALE_S:
                return False
            path.unlink()
        except OSError:
            return False
    try:
        fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return False
    os.write(fd, str(os.getpid()).encode())
    os.close(fd)
    return True


def main(argv=None, ctx=None):
    ap = argparse.ArgumentParser(description="Signals engine: collect, pre-score, judge, digest.")
    ap.add_argument("command", choices=("collect", "judge", "digest", "run", "stats"))
    ap.add_argument("--config", required=True)
    ap.add_argument("--dry-run", action="store_true", help="compute and report, write nothing")
    ap.add_argument("--source", help="only this source (collect/run)")
    ap.add_argument("--plugin", action="append", default=[], help="Python file that calls register(kind, fn)")
    args = ap.parse_args(argv)
    try:
        cfg = load_config(args.config)
        for pf in args.plugin:
            try:
                code = compile(Path(pf).read_text(encoding="utf-8"), pf, "exec")
                exec(code, {"register": register, "__name__": "signals_plugin", "__file__": pf})  # nosec: user plugin
            except Exception as e:  # noqa: BLE001
                raise ConfigError("plugin {}: {}".format(pf, e))
        conn = connect(cfg["db"])
    except (ConfigError, sqlite3.Error) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 2
    lock = None
    if args.command != "stats" and not args.dry_run and cfg["db"] != ":memory:":
        lock = cfg["db"] + ".lock"
        if not acquire_lock(lock):
            print(json.dumps({"ok": False, "error": "locked (another run in progress)"}))
            return 4
    out, code = {"ok": True, "command": args.command, "dry_run": args.dry_run, "version": __version__}, 0
    try:
        if args.command in ("collect", "run"):
            out["collect"] = collect(conn, cfg, args.source, args.dry_run, ctx)
            code = 1 if out["collect"]["errors"] else 0
        if args.command in ("judge", "run"):
            out["judge"] = judge(conn, cfg, args.dry_run, ctx)
            code = code or (1 if out["judge"]["errors"] else 0)
        if args.command in ("digest", "run"):
            dg = digest(conn, cfg, mark_shown=not args.dry_run)
            out["digest"] = dg if args.command == "digest" else {"items": len(dg["items"])}
        if args.command == "stats":
            out["stats"] = stats(conn)
    except ConfigError as e:
        out, code = {"ok": False, "error": str(e)}, 2
    finally:
        conn.close()
        if lock and os.path.exists(lock):
            os.unlink(lock)
    out["ok"] = out["ok"] and code == 0
    print(json.dumps(out, ensure_ascii=False))
    return code


if __name__ == "__main__":
    sys.exit(main())

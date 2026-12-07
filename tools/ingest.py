#!/usr/bin/env python3
"""Script-first ingestion into the vault's Machine zone (zero tokens).

Fetches YouTube channel feeds, news feeds (RSS or Atom) and daily email digest
files, and writes one Markdown note per new item into
``<vault>/Machine/01 inbox_raw/<source>/``. AI triage runs
later and only moves picks to ``02 curated/``; this script never judges.

Rules (vault plan "09 Obsidian as backend plan" section 3):
- Idempotent: item id = sha256(source:source_id)[:12]; seen ids live in
  ``03 state/<source>.json``; a re-run writes nothing new.
- Atomic writes (tmp + rename) and one lock per source.
- Every run appends one line per source to ``04 logs/YYYY-MM.md``.
- Retention: ``raw`` and ``dropped`` items older than N days move to
  ``98 Trash/<date>/`` (trash, not delete).
- Hub-ready: ``--dry-run``, one-line JSON on stdout, exit 0 ok / 1 errors /
  2 config problem. Never prints secrets (there are none: public feeds only;
  email digests carry metadata only).

Stdlib only, Python 3.9+.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

MACHINE = Path("Machine")
RAW, CURATED, STATE, LOGS = "01 inbox_raw", "02 curated", "03 state", "04 logs"
SOURCES = ("youtube", "news", "email")
YT_FEED = "https://www.youtube.com/feeds/videos.xml?channel_id={}"
UA = "vault-ingest/1.0 (+personal feed reader)"
DESC_MAX = 300
LOCK_STALE_S = 3600

NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
    "media": "http://search.yahoo.com/mrss/",
}


class ConfigError(Exception):
    pass


# ---------- helpers ----------

def item_id(source, source_id):
    return hashlib.sha256("{}:{}".format(source, source_id).encode("utf-8")).hexdigest()[:12]


def content_hash(title, desc):
    return hashlib.sha256((title + "\n" + desc).encode("utf-8")).hexdigest()[:16]


def slug(text, n=50):
    s = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE).strip()
    s = re.sub(r"\s+", " ", s)
    return (s[:n].rstrip() or "item")


def clip(text, n=DESC_MAX):
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def norm_date(value):
    """Best effort: return YYYY-MM-DD from ISO or RFC 822 dates, else ''."""
    if not value:
        return ""
    value = value.strip()
    m = re.match(r"(\d{4}-\d{2}-\d{2})", value)
    if m:
        return m.group(1)
    try:
        from email.utils import parsedate_to_datetime
        return parsedate_to_datetime(value).date().isoformat()
    except (TypeError, ValueError, IndexError):
        return ""


def yq(value):
    """YAML-safe scalar: JSON strings are valid YAML double-quoted strings."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    return json.dumps("" if value is None else str(value), ensure_ascii=False)


def atomic_write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(str(tmp), str(path))


def http_get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # nosec: public feeds
        return resp.read()


# ---------- parsing ----------

def parse_feed(xml_bytes):
    """Parse Atom (incl. YouTube) or RSS 2.0. Returns list of dicts."""
    root = ET.fromstring(xml_bytes)
    items = []
    if root.tag.endswith("feed"):  # Atom
        feed_title = (root.findtext("atom:title", "", NS) or "").strip()
        for e in root.findall("atom:entry", NS):
            vid = e.findtext("yt:videoId", "", NS)
            link_el = e.find("atom:link[@rel='alternate']", NS)
            if link_el is None:
                link_el = e.find("atom:link", NS)
            link = link_el.get("href", "") if link_el is not None else ""
            desc = (e.findtext("media:group/media:description", "", NS)
                    or e.findtext("atom:summary", "", NS)
                    or e.findtext("atom:content", "", NS))
            author = e.findtext("atom:author/atom:name", "", NS) or feed_title
            items.append({
                "source_id": vid or e.findtext("atom:id", "", NS) or link,
                "title": (e.findtext("atom:title", "", NS) or "").strip(),
                "url": link,
                "channel": author.strip(),
                "published": e.findtext("atom:published", "", NS) or e.findtext("atom:updated", "", NS),
                "desc": desc or "",
            })
    else:  # RSS 2.0
        chan = root.find("channel")
        if chan is None:
            raise ValueError("not an RSS or Atom feed")
        feed_title = (chan.findtext("title") or "").strip()
        for e in chan.findall("item"):
            link = (e.findtext("link") or "").strip()
            items.append({
                "source_id": (e.findtext("guid") or link or e.findtext("title") or "").strip(),
                "title": (e.findtext("title") or "").strip(),
                "url": link,
                "channel": feed_title,
                "published": e.findtext("pubDate") or "",
                "desc": e.findtext("description") or "",
            })
    return [i for i in items if i["source_id"]]


# ---------- vault paths ----------

class Vault:
    def __init__(self, root):
        self.root = Path(root).expanduser()
        self.machine = self.root / MACHINE

    def raw(self, source):
        return self.machine / RAW / source

    def state_file(self, source):
        return self.machine / STATE / "{}.json".format(source)

    def lock_file(self, source):
        return self.machine / STATE / "{}.lock".format(source)

    def log_file(self, now):
        return self.machine / LOGS / "{}.md".format(now.strftime("%Y-%m"))

    def config(self):
        p = self.machine / "sources.json"
        if not p.exists():
            raise ConfigError("missing {}".format(p))
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except ValueError as e:
            raise ConfigError("sources.json is not valid JSON: {}".format(e))

    def existing_ids(self, source):
        ids = set()
        for sub in (RAW, CURATED):
            d = self.machine / sub / source
            if d.is_dir():
                for f in d.glob("*.md"):
                    m = re.search(r" ([0-9a-f]{8})\.md$", f.name)
                    if m:
                        ids.add(m.group(1))
        return ids


def load_state(path):
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            pass
    return {"seen": {}, "last_run": ""}


# ---------- note ----------

def render_note(source, it, iid, now):
    pub = norm_date(it.get("published", ""))
    desc = clip(it.get("desc", ""))
    fm = [
        "---",
        "type: ingest",
        "zone: M",
        "author: {}".format(yq("script:ingest")),
        "project: all",
        "status: raw",
        "updated: {}".format(now.date().isoformat()),
        "summary: {}".format(yq(it["title"][:120])),
        "source: {}".format(source),
        "source_id: {}".format(yq(it["source_id"])),
        "id: {}".format(yq(iid)),
        "url: {}".format(yq(it.get("url", ""))),
        "title: {}".format(yq(it["title"])),
        "channel: {}".format(yq(it.get("channel", ""))),
        "published_at: {}".format(yq(pub)),
        "fetched_at: {}".format(yq(now.strftime("%Y-%m-%d %H:%M"))),
        "content_hash: {}".format(yq(content_hash(it["title"], desc))),
        "score: ",
        "curated_by: ",
        "---",
        "",
        "# {}".format(it["title"] or "(no title)"),
        "",
    ]
    if it.get("url"):
        fm.append("[Open]({})".format(it["url"]))
        fm.append("")
    if desc:
        fm.append(desc)
        fm.append("")
    return "\n".join(fm)


def note_name(it, iid, now):
    day = norm_date(it.get("published", "")) or now.date().isoformat()
    return "{} {} {}.md".format(day, slug(it["title"]), iid[:8])


# ---------- sources ----------

def collect(source, cfg, fetch, vault):
    """Return (items, errors). items: list of dicts with source_id, title..."""
    items, errors = [], []
    if source == "youtube":
        for ch in cfg.get("youtube", []):
            cid = ch.get("channel_id", "")
            if not cid:
                errors.append("youtube entry without channel_id")
                continue
            try:
                for it in parse_feed(fetch(YT_FEED.format(cid))):
                    if not it["channel"]:
                        it["channel"] = ch.get("name", "")
                    items.append(it)
            except Exception as e:  # noqa: BLE001 - one bad feed must not stop the rest
                errors.append("youtube {}: {}".format(ch.get("name", cid), type(e).__name__))
    elif source == "news":
        for feed in cfg.get("news", []):
            url = feed.get("url", "")
            if not url:
                errors.append("news entry without url")
                continue
            try:
                for it in parse_feed(fetch(url)):
                    it["channel"] = feed.get("name") or it["channel"]
                    items.append(it)
            except Exception as e:  # noqa: BLE001
                errors.append("news {}: {}".format(feed.get("name", url), type(e).__name__))
    elif source == "email":
        drop = (cfg.get("email") or {}).get("drop_dir", "")
        if not drop:
            return items, errors  # email not set up yet: not an error
        d = Path(drop).expanduser()
        if not d.is_dir():
            errors.append("email drop_dir not found")
            return items, errors
        for f in sorted(d.glob("*.json")):
            try:
                rows = json.loads(f.read_text(encoding="utf-8"))
            except ValueError:
                errors.append("email {}: bad JSON".format(f.name))
                continue
            for r in rows:
                mid = str(r.get("id", "")).strip()
                if not mid:
                    continue
                items.append({
                    "source_id": mid,
                    "title": str(r.get("subject", "")).strip() or "(no subject)",
                    "url": str(r.get("link", "")),
                    "channel": str(r.get("from", "")),
                    "published": str(r.get("date", "")),
                    "desc": "Label: {}".format(r.get("label", "")) if r.get("label") else "",
                    "_file": str(f),
                })
    return items, errors


# ---------- retention ----------

def read_fm(path):
    out = {}
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return out
    if not text.startswith("---"):
        return out
    for line in text.split("\n")[1:]:
        if line.strip() == "---":
            break
        if ":" in line:
            k, v = line.split(":", 1)
            v = v.strip()
            if v.startswith('"'):
                try:
                    v = json.loads(v)
                except ValueError:
                    v = v.strip('"')
            out[k.strip()] = v
    return out


def retention(vault, source, now, days, dry_run):
    """Move raw/dropped items older than `days` to 98 Trash/<today>/. Returns count."""
    moved = 0
    cutoff = (now - dt.timedelta(days=days)).strftime("%Y-%m-%d %H:%M")
    trash = vault.root / "98 Trash" / now.date().isoformat()
    for sub in (RAW, CURATED):
        d = vault.machine / sub / source
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.md")):
            fm = read_fm(f)
            if fm.get("status") not in ("raw", "dropped"):
                continue
            if not fm.get("fetched_at") or fm["fetched_at"] >= cutoff:
                continue
            moved += 1
            if dry_run:
                continue
            dest = trash / MACHINE / sub / source / f.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(f), str(dest))
            readme = trash / "README.txt"
            if not readme.exists():
                purge = (now + dt.timedelta(days=21)).date().isoformat()
                readme.write_text("Moved here by ingest.py retention ({} days).\n"
                                  "Purge date: {} (only with the owner's OK).\n".format(days, purge))
    return moved


# ---------- run ----------

def acquire_lock(path, now_ts):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        try:
            age = now_ts - path.stat().st_mtime
        except OSError:
            age = 0
        if age < LOCK_STALE_S:
            return False
        path.unlink()
    fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    os.write(fd, str(os.getpid()).encode())
    os.close(fd)
    return True


def run_source(vault, source, cfg, fetch, now, dry_run, retention_days):
    res = {"source": source, "new": 0, "skipped": 0, "trashed": 0, "errors": []}
    lock = vault.lock_file(source)
    if not dry_run and not acquire_lock(lock, now.timestamp()):
        res["errors"].append("locked (another run in progress)")
        return res
    try:
        state = load_state(vault.state_file(source))
        seen = state.setdefault("seen", {})
        on_disk = vault.existing_ids(source)
        items, errors = collect(source, cfg, fetch, vault)
        res["errors"].extend(errors)
        done_files = set()
        batch = set()
        for it in items:
            iid = item_id(source, it["source_id"])
            if iid in seen or iid[:8] in on_disk or iid in batch:
                res["skipped"] += 1
                continue
            batch.add(iid)
            res["new"] += 1
            if not dry_run:
                atomic_write(vault.raw(source) / note_name(it, iid, now), render_note(source, it, iid, now))
                seen[iid] = now.date().isoformat()
        for it in items:  # email digest files are done once read
            if it.get("_file"):
                done_files.add(it["_file"])
        res["trashed"] = retention(vault, source, now, retention_days, dry_run)
        if not dry_run:
            state["last_run"] = now.strftime("%Y-%m-%d %H:%M")
            atomic_write(vault.state_file(source), json.dumps(state, indent=1, sort_keys=True))
            for f in done_files:  # move processed digests aside, never delete
                p = Path(f)
                dest = p.parent / "processed" / p.name
                dest.parent.mkdir(exist_ok=True)
                shutil.move(str(p), str(dest))
            log = vault.log_file(now)
            line = "{} · {} · new {} · skipped {} · trashed {} · errors {}{}\n".format(
                now.strftime("%Y-%m-%d %H:%M"), source, res["new"], res["skipped"], res["trashed"],
                len(res["errors"]), (" · " + "; ".join(res["errors"])) if res["errors"] else "")
            log.parent.mkdir(parents=True, exist_ok=True)
            if not log.exists():
                log.write_text("# Ingest log {}\n\nOne line per source per run (ingest.py).\n\n".format(
                    now.strftime("%Y-%m")), encoding="utf-8")
            with log.open("a", encoding="utf-8") as fh:
                fh.write(line)
    finally:
        if not dry_run and lock.exists():
            lock.unlink()
    return res


def main(argv=None, fetch=http_get, now=None):
    ap = argparse.ArgumentParser(description="Ingest feeds into the vault Machine zone (zero tokens).")
    ap.add_argument("--vault", required=True, help="vault root folder")
    ap.add_argument("--source", default="all", choices=SOURCES + ("all",))
    ap.add_argument("--dry-run", action="store_true", help="show counts, write nothing")
    ap.add_argument("--retention-days", type=int, default=30)
    args = ap.parse_args(argv)
    now = now or dt.datetime.now()
    vault = Vault(args.vault)
    try:
        if not vault.root.is_dir():
            raise ConfigError("vault not found")
        cfg = vault.config()
    except ConfigError as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 2
    sources = SOURCES if args.source == "all" else (args.source,)
    results = [run_source(vault, s, cfg, fetch, now, args.dry_run, args.retention_days) for s in sources]
    ok = not any(r["errors"] for r in results)
    print(json.dumps({"ok": ok, "dry_run": args.dry_run, "results": results}, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

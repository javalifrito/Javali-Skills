import datetime as dt
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "signals"))
import signals_engine as se  # noqa: E402

NOW = dt.datetime(2026, 12, 4, 8, 0, tzinfo=dt.timezone.utc)
LONG = "Markets reacted to the announcement with a wide move across several asset classes today"

RSS = """<?xml version="1.0"?><rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/"
 xmlns:dc="http://purl.org/dc/elements/1.1/"><channel><title>Feed A</title>
<item><title>Bitcoin jumps 5% after ETF inflows</title>
<link>https://a.example/btc?utm_source=x&amp;id=7</link><guid>g1</guid>
<pubDate>Fri, 04 Dec 2026 06:30:00 GMT</pubDate><description>&lt;p&gt;{long}&lt;/p&gt;</description></item>
<item><title>Weather in Madrid stays mild</title><link>https://a.example/weather</link><guid>g2</guid>
<pubDate>Fri, 04 Dec 2026 06:00:00 GMT</pubDate><description>short</description></item>
<item><title>¡Bitcoin gratis para todos!</title><link>https://a.example/promo</link><guid>g3</guid>
<pubDate>Fri, 04 Dec 2026 06:10:00 GMT</pubDate></item>
</channel></rss>""".format(long=LONG).encode()

ATOM = b"""<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015"
 xmlns:media="http://search.yahoo.com/mrss/"><title>Chan</title>
<entry><id>yt:video:v1</id><yt:videoId>v1</yt:videoId><title>Nvidia earnings preview</title>
<link rel="alternate" href="https://www.youtube.com/watch?v=v1"/><author><name>Chan A</name></author>
<published>2026-12-04T05:00:00+00:00</published>
<media:group><media:description>Preview of the Nvidia quarterly results and what to watch for the stock</media:description></media:group></entry>
</feed>"""

GN = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>gn</title>
<item><title>Fed cuts rates by 25 basis points today</title><link>https://news.google.com/rss/articles/AAA</link>
<guid>gn1</guid><pubDate>Fri, 04 Dec 2026 06:00:00 GMT</pubDate><source url="https://reuters.com">Reuters</source></item>
<item><title>Fed cuts rates 25 basis points, markets rally</title><link>https://news.google.com/rss/articles/BBB</link>
<guid>gn2</guid><pubDate>Fri, 04 Dec 2026 06:20:00 GMT</pubDate><source url="https://ft.com">FT</source></item>
</channel></rss>"""

FAKE_LLM = """import json, re, sys
t = sys.stdin.read()
n = int(re.search(r"Score these (\\d+) items", t).group(1))
print(json.dumps([{"i": i, "score": 4, "reason": "moves rates", "labels": ["macro", "bogus"]} for i in range(1, n + 1)]))
"""


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.urls = []
        self.feeds = {}
        self.ctx = {"fetch": self.fetch, "now": NOW}

    def tearDown(self):
        self.tmp.cleanup()

    def fetch(self, url):
        self.urls.append(url)
        for k, v in self.feeds.items():
            if k in url:
                if isinstance(v, Exception):
                    raise v
                return v
        raise OSError("no feed for " + url)

    def cfg(self, sources=None, **over):
        c = {"db": str(self.dir / "s.db"),
             "sources": sources if sources is not None else [{"name": "a", "kind": "rss", "url": "https://a.example/feed"}],
             "lens": {"keywords": ["bitcoin", "inflación"], "block": ["^¡"], "threshold": 1.0, "max_queue": 50},
             "digest": {"min_score": 3, "hours": 10 ** 6}}
        for k, v in over.items():
            c.setdefault(k, {}).update(v) if isinstance(v, dict) else c.__setitem__(k, v)
        return se.load_config(c)

    def collect(self, cfg, **kw):
        conn = se.connect(cfg["db"])
        return conn, se.collect(conn, cfg, ctx=self.ctx, **kw)

    def script(self, body):
        p = self.dir / "fake.py"
        p.write_text(body)
        return [sys.executable, str(p)]


class ParsingTest(Base):
    def test_rss_and_atom(self):
        r = se.parse_feed(RSS)
        self.assertEqual(len(r), 3)
        self.assertEqual(r[0]["source_id"], "g1")
        self.assertTrue(r[0]["summary"].startswith("Markets reacted"))
        a = se.parse_feed(ATOM)
        self.assertEqual(a[0]["source_id"], "v1")
        self.assertEqual(a[0]["author"], "Chan A")
        self.assertIn("Nvidia quarterly", a[0]["summary"])

    def test_clean_url(self):
        self.assertEqual(se.clean_url("https://x.com/a?utm_source=t&id=7&fbclid=z"), "https://x.com/a?id=7")

    def test_gnews_url_and_source_outlet(self):
        u = se.gnews_url("Nvidia stock", "en-US", "US")
        self.assertIn("q=Nvidia%20stock", u)
        self.assertIn("hl=en-US&gl=US&ceid=US%3Aen", u)
        self.assertEqual(se.parse_feed(GN)[0]["author"], "Reuters")
        self.feeds["news.google.com"] = GN
        cfg = self.cfg([{"name": "g", "kind": "gnews", "queries": ["IBEX 35", "Bitcoin ETF"]}])
        self.collect(cfg)
        self.assertEqual(len(self.urls), 2)
        self.assertIn("q=IBEX%2035", self.urls[0])

    def test_youtube_url(self):
        self.feeds["channel_id=UC1"] = ATOM
        conn, s = self.collect(self.cfg([{"name": "y", "kind": "youtube", "channel_id": "UC1"}]))
        self.assertEqual(s["new"], 1)
        self.assertEqual(self.urls, ["https://www.youtube.com/feeds/videos.xml?channel_id=UC1"])


class CollectTest(Base):
    def test_id_stable_and_dedupe(self):
        self.feeds["a.example"] = RSS
        cfg = self.cfg()
        conn, s1 = self.collect(cfg)
        self.assertEqual(s1["new"], 3)
        row = conn.execute("SELECT * FROM items WHERE source_id='g1'").fetchone()
        self.assertEqual(row["url"], "https://a.example/btc?id=7")
        self.assertEqual(len(row["id"]), 16)
        s2 = se.collect(conn, cfg, ctx=self.ctx)
        self.assertEqual(s2["new"], 0)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM items").fetchone()[0], 3)

    def test_cluster(self):
        self.feeds["news.google.com"] = GN
        conn, s = self.collect(self.cfg([{"name": "g", "kind": "gnews", "queries": ["fed"]}]))
        rows = conn.execute("SELECT * FROM items").fetchall()
        self.assertEqual(len({r["cluster"] for r in rows}), 1)
        self.assertEqual({r["cluster_size"] for r in rows}, {2})

    def test_unrelated_titles_do_not_cluster(self):
        self.feeds["a.example"] = RSS
        conn, _ = self.collect(self.cfg())
        self.assertEqual(conn.execute("SELECT COUNT(DISTINCT cluster) FROM items").fetchone()[0], 3)

    def test_prescore_block_and_threshold(self):
        self.feeds["a.example"] = RSS
        conn, _ = self.collect(self.cfg())
        st = {r["source_id"]: r["status"] for r in conn.execute("SELECT source_id, status FROM items")}
        self.assertEqual(st, {"g1": "queued", "g2": "skipped", "g3": "skipped"})
        self.assertGreater(conn.execute("SELECT pre_score FROM items WHERE source_id='g1'").fetchone()[0], 1.0)
        cfg2 = self.cfg(lens={"threshold": 99})
        cfg2["db"] = str(self.dir / "t2.db")
        conn2, _ = self.collect(cfg2)
        self.assertEqual(conn2.execute("SELECT COUNT(*) FROM items WHERE status='queued'").fetchone()[0], 0)

    def test_accent_folded_keyword(self):
        self.feeds["a.example"] = RSS.replace(b"Weather in Madrid stays mild", b"La INFLACION sube en Espana")
        conn, _ = self.collect(self.cfg(lens={"threshold": 0.5}))
        self.assertEqual(conn.execute("SELECT status FROM items WHERE source_id='g2'").fetchone()[0], "queued")

    def test_x_without_bridge_skipped(self):
        cfg = self.cfg([{"name": "xx", "kind": "x", "handle": "someone"}])
        conn, s = self.collect(cfg)
        self.assertEqual((s["errors"], s["new"]), (0, 0))
        self.assertEqual(s["skipped_sources"], ["xx"])
        self.assertTrue(any("bridge_url" in n for n in s["notes"]))
        self.feeds["bridge.example"] = GN
        cfg = self.cfg([{"name": "xx", "kind": "x", "handle": "someone", "bridge_url": "https://bridge.example/{handle}"}])
        _, s = self.collect(cfg)
        self.assertEqual(s["new"], 2)
        self.assertEqual(self.urls[-1], "https://bridge.example/someone")

    def test_email_drop_folder(self):
        drop = self.dir / "drop"
        drop.mkdir()
        (drop / "a.eml").write_bytes(b"From: Bank <b@x.com>\nSubject: Inflacion data due\nDate: Fri, 04 Dec 2026 06:00:00 +0000\n"
                                     b"Message-ID: <m1@x>\nContent-Type: text/plain\n\nBody text of the mail.\n")
        conn, s = self.collect(self.cfg([{"name": "mail", "kind": "email", "drop_dir": str(drop)}]))
        self.assertEqual(s["new"], 1)
        self.assertFalse((drop / "a.eml").exists())
        self.assertTrue((drop / "done" / "a.eml").exists())
        self.assertIn("Body text", conn.execute("SELECT summary FROM items").fetchone()[0])

    def test_jsonl(self):
        p = self.dir / "in.jsonl"
        p.write_text(json.dumps({"title": "Own item", "url": "https://o.example/1"}) + "\nnot json\n"
                     + json.dumps({"title": "By id", "source_id": "abc"}) + "\n" + json.dumps({"title": "no id"}) + "\n")
        conn, s = self.collect(self.cfg([{"name": "j", "kind": "jsonl", "path": str(p)}]))
        self.assertEqual(s["new"], 2)

    def test_failed_source_does_not_block_others(self):
        self.feeds["a.example"] = RSS
        self.feeds["bad.example"] = OSError("boom")
        cfg = self.cfg([{"name": "bad", "kind": "rss", "url": "https://bad.example/f"},
                        {"name": "a", "kind": "rss", "url": "https://a.example/feed"}])
        _, s = self.collect(cfg)
        self.assertEqual((s["errors"], s["new"]), (1, 3))

    def test_dry_run_writes_nothing(self):
        self.feeds["a.example"] = RSS
        conn, s = self.collect(self.cfg(), dry_run=True)
        self.assertEqual(s["new"], 3)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM items").fetchone()[0], 0)

    def test_custom_collector_and_pool(self):
        se.register("custom", lambda src, ctx: [{"title": "Bitcoin custom item", "source_id": "c1"}])
        conn, s = self.collect(self.cfg([{"name": "c", "kind": "custom"}]))
        self.assertEqual(s["new"], 1)
        p = se.pool(conn, hours=10 ** 6, statuses=["queued", "new"])
        self.assertEqual(p[0]["title"], "Bitcoin custom item")
        self.assertEqual(p[0]["tags"], [])


class JudgeTest(Base):
    def queued(self, **judge):
        self.feeds["a.example"] = RSS
        cfg = self.cfg(judge=dict({"backend": "command", "batch_size": 25}, **judge))
        conn, _ = self.collect(cfg)
        return conn, cfg

    def lens_file(self):
        p = self.dir / "lens.md"
        p.write_text("system prompt")
        return str(p)

    def test_command_backend_and_digest(self):
        conn, cfg = self.queued(command=self.script(FAKE_LLM))
        cfg["lens"]["file"] = self.lens_file()
        r = se.judge(conn, cfg, ctx=self.ctx)
        self.assertEqual((r["judged"], r["batches"], r["errors"]), (1, 1, []))
        j = conn.execute("SELECT * FROM judgments").fetchone()
        self.assertEqual((j["score"], json.loads(j["labels"])), (4, ["macro", "bogus"]))
        d = se.digest(conn, cfg)
        self.assertEqual(len(d["items"]), 1)
        self.assertIn("## macro", d["markdown"])
        self.assertEqual(conn.execute("SELECT status FROM items WHERE source_id='g1'").fetchone()[0], "shown")
        self.assertEqual(se.digest(conn, cfg)["items"], [])

    def test_labels_filtered_when_lens_lists_them(self):
        conn, cfg = self.queued(command=self.script(FAKE_LLM))
        cfg["lens"].update({"file": self.lens_file(), "labels": ["macro"]})
        se.judge(conn, cfg, ctx=self.ctx)
        self.assertEqual(json.loads(conn.execute("SELECT labels FROM judgments").fetchone()[0]), ["macro"])

    def test_invalid_json_keeps_queued(self):
        conn, cfg = self.queued(command=self.script("print('not json')"))
        cfg["lens"]["file"] = self.lens_file()
        r = se.judge(conn, cfg, ctx=self.ctx)
        self.assertEqual(r["judged"], 0)
        self.assertTrue(r["errors"])
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM items WHERE status='queued'").fetchone()[0], 1)

    def test_export_import(self):
        f = self.dir / "batch.md"
        conn, cfg = self.queued(backend="export", file=str(f))
        cfg["lens"]["file"] = self.lens_file()
        r = se.judge(conn, cfg, ctx=self.ctx)
        self.assertEqual(r["exported"], 1)
        self.assertIn("Score these 1 items", f.read_text())
        ids = json.loads(Path(str(f) + ".map.json").read_text())["ids"]
        Path(str(f) + ".answer.json").write_text(
            '```json\n[{"i": 1, "score": 5, "reason": "big", "labels": ["crypto"]}]\n```')
        r = se.judge(conn, cfg, ctx=self.ctx)
        self.assertEqual(r["judged"], 1)
        self.assertEqual(conn.execute("SELECT score FROM judgments WHERE item_id=?", (ids[0],)).fetchone()[0], 5)
        self.assertFalse(Path(str(f) + ".answer.json").exists())

    def test_anthropic_backend_and_daily_cap(self):
        conn, cfg = self.queued(backend="anthropic", batch_size=1, max_batches=5, daily_usd_cap=0.5)
        cfg["lens"]["file"] = self.lens_file()
        # make 3 queued items
        for n in range(2):
            conn.execute("INSERT INTO items (id, source, kind, source_id, url, title, summary, author, published_at, "
                         "fetched_at, tags, cluster, pre_score, status) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                         ("id%d" % n, "a", "rss", "s", "", "t%d" % n, "", "", "2026-12-04T06:00:00+00:00",
                          "2026-12-04T06:00:00+00:00", "[]", "id%d" % n, 5, "queued"))
        calls = []

        def post(url, headers, body):
            calls.append((url, headers, json.loads(body)))
            return json.dumps({"content": [{"type": "text", "text": '[{"i":1,"score":3,"reason":"r","labels":["macro"]}]'}],
                               "usage": {"input_tokens": 1000000, "output_tokens": 0}}).encode()

        ctx = dict(self.ctx, post=post)
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "k"}):
            r = se.judge(conn, cfg, ctx=ctx)
        self.assertEqual(r["batches"], 1)  # $1.00 spent > $0.5 cap: second batch refused
        self.assertEqual(r["stopped"], "daily cap")
        self.assertEqual(r["cost_usd"], 1.0)
        self.assertEqual(calls[0][0], "https://api.anthropic.com/v1/messages")
        self.assertEqual(calls[0][1]["x-api-key"], "k")
        self.assertEqual(calls[0][1]["anthropic-version"], "2023-06-01")
        self.assertEqual(calls[0][2]["model"], "claude-haiku-5-5")
        self.assertEqual(r["queued_left"], 2)

    def test_backend_none_is_noop(self):
        self.feeds["a.example"] = RSS
        cfg = self.cfg()
        conn, _ = self.collect(cfg)
        self.assertEqual(se.judge(conn, cfg)["judged"], 0)
        self.assertEqual(se.digest(conn, cfg, mark_shown=False)["items"], [])  # pre_score 1.x < min_score 3


class ConfigCliTest(Base):
    def test_config_errors(self):
        for bad in ({}, {"db": "x", "sources": "no"}, {"db": "x", "sources": [{"name": "a"}]},
                    {"db": "x", "sources": [], "judge": {"backend": "magic"}},
                    {"db": "x", "sources": [], "lens": {"block": ["("]}},
                    {"db": "x", "sources": [], "judge": {"backend": "command"}}):
            with self.assertRaises(se.ConfigError):
                se.load_config(bad)

    def run_cli(self, argv, ctx=None):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = se.main(argv, ctx)
        return code, json.loads(buf.getvalue())

    def test_exit_codes(self):
        code, out = self.run_cli(["collect", "--config", str(self.dir / "missing.json")])
        self.assertEqual((code, out["ok"]), (2, False))
        cfgp = self.dir / "c.json"
        cfgp.write_text(json.dumps({"db": "s.db", "sources": [{"name": "a", "kind": "rss", "url": "https://a.example/f"}],
                                    "lens": {"keywords": ["bitcoin"]}}))
        self.feeds["a.example"] = RSS
        code, out = self.run_cli(["collect", "--config", str(cfgp)], self.ctx)
        self.assertEqual((code, out["collect"]["new"]), (0, 3))
        self.assertTrue((self.dir / "s.db").exists())
        code, out = self.run_cli(["stats", "--config", str(cfgp)])
        self.assertEqual(code, 0)
        self.assertEqual(out["stats"]["items"]["queued"], 1)
        self.feeds["a.example"] = OSError("down")
        code, out = self.run_cli(["collect", "--config", str(cfgp)], self.ctx)
        self.assertEqual(code, 1)
        (self.dir / "s.db.lock").write_text("1")
        code, out = self.run_cli(["collect", "--config", str(cfgp)], self.ctx)
        self.assertEqual(code, 4)

    def test_plugin_flag(self):
        plug = self.dir / "plug.py"
        plug.write_text("register('mine', lambda s, c: [{'title': 'Plugin item here', 'source_id': 'p1'}])\n")
        cfgp = self.dir / "c.json"
        cfgp.write_text(json.dumps({"db": "s.db", "sources": [{"name": "m", "kind": "mine"}]}))
        code, out = self.run_cli(["collect", "--config", str(cfgp), "--plugin", str(plug)])
        self.assertEqual((code, out["collect"]["new"]), (0, 1))



class SpeedTests(unittest.TestCase):
    """v0.2.0: parallel fetch gives the same store as serial; WAL; gzip; runs index."""

    def _cfg(self, db, workers):
        srcs = [{"name": "f{}".format(i), "kind": "rss", "url": "http://f/{}".format(i)} for i in range(6)]
        return se.load_config({"db": db, "sources": srcs, "fetch_workers": workers,
                               "lens": {"keywords": [], "block": [], "threshold": -1000, "max_queue": 1000},
                               "judge": {"backend": "none"}})

    def _feed(self, url, timeout=0):
        n = url.rsplit("/", 1)[-1]
        if n == "3":
            raise OSError("boom")
        return RSS.replace(b"g1", "g1-{}".format(n).encode()).replace(b"/btc", "/btc{}".format(n).encode())

    def _run(self, workers):
        with tempfile.TemporaryDirectory() as d:
            cfg = self._cfg(os.path.join(d, "s.db"), workers)
            conn = se.connect(cfg["db"])
            res = se.collect(conn, cfg, ctx={"fetch": self._feed, "now": NOW})
            rows = [tuple(r) for r in conn.execute("SELECT id, source, title, cluster, status FROM items ORDER BY id")]
            conn.close()
            return res, rows

    def test_parallel_equals_serial(self):
        r1, rows1 = self._run(1)
        r8, rows8 = self._run(8)
        self.assertEqual(rows1, rows8)
        self.assertEqual([(s["source"], s["new"], bool(s["error"])) for s in r1["sources"]],
                         [(s["source"], s["new"], bool(s["error"])) for s in r8["sources"]])
        self.assertEqual(r8["errors"], 1)  # the failing feed is isolated, the other five stored

    def test_wal_and_runs_index(self):
        with tempfile.TemporaryDirectory() as d:
            conn = se.connect(os.path.join(d, "s.db"))
            self.assertEqual(conn.execute("PRAGMA journal_mode").fetchone()[0], "wal")
            names = [r[1] for r in conn.execute("PRAGMA index_list(runs)")]
            self.assertIn("runs_step_at", names)
            conn.close()

    def test_http_get_sends_gzip_and_decodes(self):
        import gzip as gz

        class Resp(io.BytesIO):
            headers = {"Content-Encoding": "gzip"}
            def __enter__(self): return self
            def __exit__(self, *a): return False
        seen = {}

        def fake_open(req, timeout=0):
            seen["ae"] = req.get_header("Accept-encoding")
            return Resp(gz.compress(b"<rss/>"))
        with mock.patch.object(se.urllib.request, "urlopen", fake_open):
            self.assertEqual(se.http_get("http://x"), b"<rss/>")
        self.assertEqual(seen["ae"], "gzip")

if __name__ == "__main__":
    unittest.main()

"""Ingestion Service and hybrid retrieval.

The PoC index is lexical (BM25 + character n-grams), so it runs with no model download.
The target design replaces the n-gram half with BGE-M3 vectors in pgvector behind the same search() call.
"""
import hashlib
import math
import pathlib
import re
from collections import Counter
from .safeguards import is_injection, mask_pii
from .text import NORMALISER_VERSION, normalise, terms

INDEX_VERSION = f"lexical-v1/{NORMALISER_VERSION}"
OCR_AUTO_INDEX = 0.85   # at or above: index automatically
OCR_REJECT = 0.60       # below: reject and rescan; between the two: human review
MIN_COVERAGE = 0.50     # weighted share of the question's terms the best chunk must contain


class VectorDBDown(Exception):
    pass


def parse(path):
    raw = pathlib.Path(path).read_text(encoding="utf-8")
    _, head, body = raw.split("---\n", 2)
    meta = dict(line.split(": ", 1) for line in head.strip().splitlines())
    clauses = re.findall(r"^## (\d+) (.+)\n([\s\S]+?)(?=^## |\Z)", body, re.M)
    meta["hash"] = hashlib.sha256((raw + INDEX_VERSION).encode()).hexdigest()
    return meta, [(int(n), t.strip(), " ".join(b.split())) for n, t, b in clauses]


def ingest(db, folder):
    """Hash-based sync: only new or changed documents are re-indexed; removed files are deleted."""
    report = {"added": [], "updated": [], "unchanged": [], "deleted": [], "review": [], "rejected": [], "quarantined": []}
    known = dict(db.execute("SELECT doc_id, hash FROM documents"))
    seen = set()
    for path in sorted(pathlib.Path(folder).glob("*.md")):
        meta, clauses = parse(path)
        doc = meta["doc_id"]
        seen.add(doc)
        if known.get(doc) == meta["hash"]:
            report["unchanged"].append(doc)
            continue
        conf = float(meta.get("ocr_confidence", 1))
        if any(is_injection(b) for _, _, b in clauses):
            status = "quarantined"
        elif conf < OCR_REJECT:
            status = "rejected"
        elif conf < OCR_AUTO_INDEX:
            status = "review"
        else:
            status = "active"
        db.execute("DELETE FROM chunks WHERE doc_id=?", (doc,))
        db.execute("REPLACE INTO documents VALUES(?,?,?,?,?)", (doc, meta["title"], meta["version"], meta["hash"], status))
        if status == "active":
            report["updated" if doc in known else "added"].append(doc)
            db.executemany("INSERT INTO chunks VALUES(?,?,?,?,?,?,?,?)", [
                (doc, meta["title"], meta["version"], n, t, mask_pii(b)[0], meta["roles"], INDEX_VERSION) for n, t, b in clauses])
        else:
            report[status].append(doc)
    for doc in set(known) - seen:
        db.execute("DELETE FROM chunks WHERE doc_id=?", (doc,))
        db.execute("DELETE FROM documents WHERE doc_id=?", (doc,))
        report["deleted"].append(doc)
    db.commit()
    return report


def _grams(s):
    s = " ".join(terms(s))
    return Counter(s[i:i + 3] for i in range(len(s) - 2))


class Index:
    def __init__(self, db):
        rows = db.execute("SELECT doc_id,title,version,clause,heading,body,roles FROM chunks WHERE index_version=?", (INDEX_VERSION,))
        self.chunks = []
        for r in rows:
            c = dict(zip(("doc_id", "title", "version", "clause", "heading", "body", "roles"), r))
            full = f"{c['title']} {c['heading']} {c['heading']} {c['body']}"
            c["tf"], c["grams"] = Counter(terms(full)), _grams(full)
            c["roles"] = set(c["roles"].split(","))
            self.chunks.append(c)
        n = len(self.chunks)
        df = Counter(t for c in self.chunks for t in c["tf"])
        self.idf = {t: math.log(1 + (n - d + .5) / (d + .5)) for t, d in df.items()}
        self.max_idf = math.log(1 + (n + .5) / .5)
        self.avg = sum(sum(c["tf"].values()) for c in self.chunks) / max(n, 1)

    def search(self, query, role, k=20, top=5, down=False):
        if down:
            raise VectorDBDown
        q, qg = set(terms(query)), _grams(query)
        weight = {t: self.idf.get(t, self.max_idf) for t in q}
        hits = []
        for c in self.chunks:
            if role not in c["roles"]:      # access filter runs before scoring, never after
                continue
            size = sum(c["tf"].values())
            bm25 = sum(weight[t] * c["tf"][t] * 2.2 / (c["tf"][t] + 1.2 * (.25 + .75 * size / self.avg)) for t in q)
            dot = sum(v * c["grams"][g] for g, v in qg.items())
            norm = math.sqrt(sum(v * v for v in qg.values()) * sum(v * v for v in c["grams"].values())) or 1
            coverage = sum(weight[t] for t in q if c["tf"][t]) / (sum(weight.values()) or 1)
            hits.append((bm25 + 5 * dot / norm, coverage, c))
        hits = sorted(hits, key=lambda h: -h[0])[:k]
        return [dict(c, score=round(s, 2), coverage=round(cov, 2)) for s, cov, c in sorted(hits, key=lambda h: (-h[1] * h[0]))[:top]]

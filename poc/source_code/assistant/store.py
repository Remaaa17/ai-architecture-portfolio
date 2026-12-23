"""Chatbot DB: conversations, audit log, feedback, document registry and chunks."""
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS turns(id INTEGER PRIMARY KEY, conversation_id TEXT, user_id TEXT, role TEXT, content TEXT, at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS turns_conv ON turns(conversation_id, id);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, trace_id TEXT, user_id TEXT, user_role TEXT, action TEXT, detail TEXT, at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS feedback(trace_id TEXT, user_id TEXT, rating INTEGER, question TEXT, answer TEXT, at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS documents(doc_id TEXT PRIMARY KEY, title TEXT, version INTEGER, hash TEXT, status TEXT);
CREATE TABLE IF NOT EXISTS chunks(doc_id TEXT, title TEXT, version INTEGER, clause INTEGER, heading TEXT, body TEXT, roles TEXT, index_version TEXT);
"""
WINDOW = 8  # last 8 turns (4 exchanges) stay verbatim; older turns are compacted


def connect(path):
    db = sqlite3.connect(path, check_same_thread=False)
    db.executescript(SCHEMA)
    return db


def add_turn(db, conv, user, role, content):
    db.execute("INSERT INTO turns(conversation_id,user_id,role,content) VALUES(?,?,?,?)", (conv, user, role, content))
    db.commit()


def history(db, conv, user):
    """Returns (summary of older turns, recent turns verbatim). Filtered by owner as well as conversation."""
    rows = db.execute("SELECT role,content FROM turns WHERE conversation_id=? AND user_id=? ORDER BY id", (conv, user)).fetchall()
    old, recent = rows[:-WINDOW], rows[-WINDOW:]
    asked = [c[:80] for r, c in old if r == "user"]
    return ("Earlier the user asked: " + " | ".join(asked)) if asked else "", recent


def audit(db, trace, user, role, action, detail=""):
    db.execute("INSERT INTO audit(trace_id,user_id,user_role,action,detail) VALUES(?,?,?,?,?)", (trace, user, role, action, detail))
    db.commit()

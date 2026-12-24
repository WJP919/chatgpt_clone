"""Single-process local storage. Keep model I/O outside SQLite transactions."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "chat.db"


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


@contextmanager
def connect(*, write=False):
    db = sqlite3.connect(DB_PATH, timeout=3)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys = ON")
        with db:
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
    finally:
        db.close()


def initialize():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS conversations (
                id TEXT PRIMARY KEY, profile_id TEXT NOT NULL, title TEXT NOT NULL,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY,
                conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
                seq INTEGER NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                content TEXT NOT NULL DEFAULT '', reasoning_content TEXT NOT NULL DEFAULT '',
                question_id TEXT UNIQUE REFERENCES messages(id) ON DELETE CASCADE,
                request_id TEXT UNIQUE, mode TEXT, status TEXT NOT NULL,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                UNIQUE(conversation_id, seq)
            );
            CREATE UNIQUE INDEX IF NOT EXISTS one_generation_per_chat
            ON messages(conversation_id) WHERE status='generating';
        """)
        db.execute("UPDATE messages SET status='interrupted', updated_at=? WHERE status='generating'", (now(),))


def check_conversation(db, profile, cid, *, require_idle=False):
    if not db.execute("SELECT 1 FROM conversations WHERE id=? AND profile_id=?", (cid, profile)).fetchone():
        raise HTTPException(404, "会话不存在，请刷新列表。")
    if require_idle and db.execute(
        "SELECT 1 FROM messages WHERE conversation_id=? AND status='generating'", (cid,)
    ).fetchone():
        raise HTTPException(409, "这条会话仍在生成，请稍后重试。")


def begin_turn(profile, body):
    cid, qid, rid = str(body.conversation_id), str(body.question_id), str(body.request_id)
    stamp = now()
    with connect(write=True) as db:
        check_conversation(db, profile, cid, require_idle=True)
        seq = db.execute("SELECT COALESCE(MAX(seq),0) FROM messages WHERE conversation_id=?", (cid,)).fetchone()[0]
        question = db.execute("SELECT * FROM messages WHERE id=?", (qid,)).fetchone()
        if question:
            if (question["role"] != "user" or question["conversation_id"] != cid
                    or question["content"] != body.content or question["seq"] != seq - 1):
                raise HTTPException(409, "只能重试当前会话的最后一个原问题。")
            answer = db.execute("SELECT * FROM messages WHERE question_id=?", (qid,)).fetchone()
            if answer["mode"] != body.mode:
                raise HTTPException(409, "重试时请沿用原模式。")
            if answer["status"] == "completed":
                return answer["id"], [], dict(answer)
            if answer["request_id"] == rid:
                raise HTTPException(409, "请使用新的请求 ID 重试。")
            aid = answer["id"]
            db.execute("""UPDATE messages SET content='', reasoning_content='', status='generating',
                          request_id=?, updated_at=? WHERE id=?""", (rid, stamp, aid))
        else:
            aid = str(uuid4())
            db.execute("""INSERT INTO messages(id, conversation_id, seq, role, content, status, created_at, updated_at)
                          VALUES(?,?,?,'user',?,'completed',?,?)""", (qid, cid, seq + 1, body.content, stamp, stamp))
            db.execute("""INSERT INTO messages(id, conversation_id, seq, role, question_id, request_id, mode,
                          status, created_at, updated_at) VALUES(?,?,?,'assistant',?,?,?,'generating',?,?)""",
                       (aid, cid, seq + 2, qid, rid, body.mode, stamp, stamp))
        title = " ".join(body.content.split())[:28]
        db.execute("""UPDATE conversations SET updated_at=?, title=CASE WHEN ?=0 THEN ? ELSE title END
                      WHERE id=?""", (stamp, seq, title, cid))

        # Only whole, completed pairs from this conversation, newest first.
        pairs = db.execute("""SELECT q.content AS question, a.content AS answer
                              FROM messages a JOIN messages q ON a.question_id=q.id
                              WHERE a.conversation_id=? AND a.status='completed'
                              ORDER BY a.seq DESC LIMIT 20""", (cid,))
        history = []
        remaining = 32000 - len(body.content)
        for pair in pairs:
            remaining -= len(pair["question"]) + len(pair["answer"])
            if remaining < 0:
                break
            history.append(pair)

    messages = []
    for pair in reversed(history):
        messages.extend([{"role": "user", "content": pair["question"]},
                         {"role": "assistant", "content": pair["answer"]}])
    messages.append({"role": "user", "content": body.content})
    return aid, messages, None


def finish_turn(aid, rid, status, content, reasoning):
    # A late disconnect must not overwrite a completed answer or a newer retry.
    with connect(write=True) as db:
        db.execute("""UPDATE messages SET content=?, reasoning_content=?, status=?, updated_at=?
                      WHERE id=? AND request_id=? AND status='generating'""",
                   (content, reasoning, status, now(), aid, rid))

from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Header

from . import db

router = APIRouter(prefix="/api/conversations")
Profile = Annotated[UUID, Header(alias="X-Profile-Id")]


@router.post("", status_code=201)
def create(profile: Profile):
    cid, stamp = str(uuid4()), db.now()
    with db.connect(write=True) as conn:
        conn.execute("""INSERT INTO conversations(id, profile_id, title, created_at, updated_at)
                        VALUES(?, ?, '新对话', ?, ?)""", (cid, str(profile), stamp, stamp))
    return {"id": cid, "title": "新对话", "created_at": stamp, "updated_at": stamp}


@router.get("")
def conversations(profile: Profile):
    with db.connect() as conn:
        rows = conn.execute("""SELECT id, title, created_at, updated_at FROM conversations
                               WHERE profile_id=? ORDER BY updated_at DESC""", (str(profile),))
        return [dict(row) for row in rows]


@router.get("/{cid}/messages")
def messages(profile: Profile, cid: UUID):
    with db.connect() as conn:
        db.check_conversation(conn, str(profile), str(cid))
        return [dict(row) for row in conn.execute(
            "SELECT * FROM messages WHERE conversation_id=? ORDER BY seq", (str(cid),)
        )]


@router.delete("/{cid}", status_code=204)
def delete(profile: Profile, cid: UUID):
    with db.connect(write=True) as conn:
        db.check_conversation(conn, str(profile), str(cid), require_idle=True)
        conn.execute("DELETE FROM conversations WHERE id=?", (str(cid),))

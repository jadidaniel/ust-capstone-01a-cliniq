"""Mock claims database (SQLite). Every read is filtered by who is asking."""
import json
import secrets
import sqlite3

from app.config import ROOT, VAR

DB = VAR / "claims_mock.db"


class NotFound(Exception):
    """Same answer for 'does not exist' and 'not yours', so nothing leaks."""


def _db():
    con = sqlite3.connect(DB, timeout=10)
    con.execute("CREATE TABLE IF NOT EXISTS claims(seq INTEGER PRIMARY KEY, id TEXT UNIQUE, payer TEXT, body TEXT)")
    return con


def reference():
    return json.loads((ROOT / "data" / "reference_data.json").read_text(encoding="utf-8"))


def seed():
    con = _db()
    with con:
        if not con.execute("SELECT 1 FROM claims LIMIT 1").fetchone():
            for c in json.loads((ROOT / "data" / "claims.json").read_text(encoding="utf-8")):
                con.execute("INSERT INTO claims(id,payer,body) VALUES(?,?,?)", (c["claim_id"], c["payer"], json.dumps(c)))
    con.close()


def _rows(sql, args=()):
    con = _db()
    try:
        return con.execute(sql, args).fetchall()
    finally:
        con.close()


def list_claims(user):
    marks = ",".join("?" * len(user["payers"]))
    return [json.loads(b) for (b,) in _rows(f"SELECT body FROM claims WHERE payer IN ({marks}) ORDER BY seq", user["payers"])]


def get_claim(user, claim_id):
    marks = ",".join("?" * len(user["payers"]))
    rows = _rows(f"SELECT seq, body FROM claims WHERE id=? AND payer IN ({marks})", (claim_id, *user["payers"]))
    if not rows:
        raise NotFound("claim not found")
    seq, body = rows[0]
    history = [json.loads(b) for (b,) in _rows("SELECT body FROM claims WHERE seq<?", (seq,))]
    return json.loads(body), history


def add_claim(user, claim):
    if not isinstance(claim, dict) or claim.get("payer") not in user["payers"]:
        raise ValueError("claim must be an object with a payer you work for")
    claim = {**claim, "claim_id": "CLM-N" + secrets.token_hex(4)}  # the server picks the id
    con = _db()
    with con:
        con.execute("INSERT INTO claims(id,payer,body) VALUES(?,?,?)", (claim["claim_id"], claim["payer"], json.dumps(claim)))
    con.close()
    return claim["claim_id"]

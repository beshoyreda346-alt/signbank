"""SQLite helpers. One connection per request, always with parameters (?) so SQL injection is impossible."""
import os
import sqlite3
from contextlib import contextmanager
from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  email         TEXT NOT NULL UNIQUE,
  full_name     TEXT NOT NULL,
  phone         TEXT,
  password_hash TEXT NOT NULL,
  role          TEXT NOT NULL DEFAULT 'customer' CHECK (role IN ('customer','staff')),
  created_at    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
  token_hash TEXT PRIMARY KEY,           -- we store only a hash of the cookie value
  user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS password_reset_tokens (
  token_hash TEXT PRIMARY KEY,           -- raw, emailed token is never stored
  user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_password_reset_expiry ON password_reset_tokens(expires_at);
CREATE TABLE IF NOT EXISTS recognition_provenance_uses (
  nonce      TEXT PRIMARY KEY,
  expires_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_recognition_provenance_expiry ON recognition_provenance_uses(expires_at);
CREATE TABLE IF NOT EXISTS rate_limit_events (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  scope        TEXT NOT NULL,
  subject      TEXT NOT NULL,
  attempted_at REAL NOT NULL,
  expires_at   REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_rate_limit_lookup ON rate_limit_events(scope, subject, expires_at);
CREATE INDEX IF NOT EXISTS idx_rate_limit_expiry ON rate_limit_events(expires_at);
CREATE TABLE IF NOT EXISTS requests (
  id                INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id           INTEGER NOT NULL REFERENCES users(id),
  client_request_id TEXT NOT NULL,       -- idempotency key from the browser
  text              TEXT NOT NULL,
  source            TEXT NOT NULL CHECK (source IN ('sign','typed')),
  confidence        REAL,
  was_edited        INTEGER NOT NULL DEFAULT 0,
  status            TEXT NOT NULL DEFAULT 'new' CHECK (status IN ('new','answered')),
  reply_text        TEXT,
  replied_at        TEXT,
  replied_by        INTEGER REFERENCES users(id),
  created_at        TEXT NOT NULL,
  UNIQUE (user_id, client_request_id)
);
CREATE INDEX IF NOT EXISTS idx_requests_status ON requests(status, id);
"""


def connect(path):
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    return conn


def init_db(path):
    conn = connect(path)
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()


def get_db():
    if 'db' not in g:
        g.db = connect(current_app.config['DB_PATH'])
    return g.db


def close_db(_exc=None):
    conn = g.pop('db', None)
    if conn is not None:
        conn.close()


def query_one(sql, args=()):
    return get_db().execute(sql, args).fetchone()


def query_all(sql, args=()):
    return get_db().execute(sql, args).fetchall()


def execute(sql, args=()):
    conn = get_db()
    cur = conn.execute(sql, args)
    conn.commit()
    return cur


@contextmanager
def transaction():
    """Run related writes atomically; BEGIN IMMEDIATE serializes SQLite writers."""
    conn = get_db()
    conn.execute('BEGIN IMMEDIATE')
    try:
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise

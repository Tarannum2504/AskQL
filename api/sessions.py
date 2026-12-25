import secrets
import sqlite3
import threading
import time
from dataclasses import dataclass
from typing import Any


@dataclass
class Session:
    session_id: str
    conn: sqlite3.Connection
    schema_text: str
    tables: list[dict[str, Any]]
    created_at: float
    last_used: float


class SessionBusyError(Exception):
    """Raised when max_sessions capacity is reached."""


class SessionStore:
    def __init__(
        self,
        ttl_seconds: float = 1800.0,
        max_sessions: int = 50,
        clock=time.monotonic,
    ):
        self._ttl_seconds = ttl_seconds
        self._max_sessions = max_sessions
        self._clock = clock
        self._lock = threading.Lock()
        self._sessions: dict[str, Session] = {}

    def _evict_expired_locked(self, now: float) -> None:
        expired_ids = [
            sid
            for sid, sess in self._sessions.items()
            if (now - sess.last_used) >= self._ttl_seconds
        ]
        for sid in expired_ids:
            sess = self._sessions.pop(sid)
            try:
                sess.conn.close()
            except Exception:
                pass

    def create(
        self,
        conn: sqlite3.Connection,
        schema_text: str,
        tables: list[dict[str, Any]],
    ) -> Session:
        now = self._clock()
        with self._lock:
            self._evict_expired_locked(now)
            if len(self._sessions) >= self._max_sessions:
                raise SessionBusyError("Server is busy; maximum active sessions reached.")
            sid = secrets.token_urlsafe(16)
            sess = Session(
                session_id=sid,
                conn=conn,
                schema_text=schema_text,
                tables=tables,
                created_at=now,
                last_used=now,
            )
            self._sessions[sid] = sess
            return sess

    def get(self, session_id: str) -> Session | None:
        now = self._clock()
        with self._lock:
            self._evict_expired_locked(now)
            sess = self._sessions.get(session_id)
            if sess is None:
                return None
            sess.last_used = now
            return sess

    def delete(self, session_id: str) -> bool:
        with self._lock:
            sess = self._sessions.pop(session_id, None)
            if sess is None:
                return False
            try:
                sess.conn.close()
            except Exception:
                pass
            return True

    def close_all(self) -> None:
        with self._lock:
            for sess in self._sessions.values():
                try:
                    sess.conn.close()
                except Exception:
                    pass
            self._sessions.clear()

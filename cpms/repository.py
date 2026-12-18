import json, sqlite3
from dataclasses import asdict, is_dataclass
from datetime import datetime
from decimal import Decimal
from enum import Enum
from pathlib import Path

class SQLiteStore:
    """Small persistence adapter. Records are stored as JSON payloads with indexed type/id columns."""
    def __init__(self, path="cpms.db"):
        self.path=str(path)
        with self.connect() as c:
            c.execute("""CREATE TABLE IF NOT EXISTS records(
                entity_type TEXT NOT NULL, entity_id TEXT NOT NULL, payload TEXT NOT NULL,
                PRIMARY KEY(entity_type, entity_id))""")
            c.execute("""CREATE TABLE IF NOT EXISTS audit(
                audit_id INTEGER PRIMARY KEY AUTOINCREMENT, actor_id TEXT, action TEXT,
                target_id TEXT, created_at TEXT NOT NULL)""")
    def connect(self): return sqlite3.connect(self.path)
    def save(self, kind, obj, id_field):
        payload=json.dumps(asdict(obj) if is_dataclass(obj) else obj, default=self._encode)
        with self.connect() as c:
            c.execute("INSERT INTO records VALUES(?,?,?) ON CONFLICT(entity_type,entity_id) DO UPDATE SET payload=excluded.payload",
                      (kind, (obj[id_field] if isinstance(obj, dict) else getattr(obj,id_field)), payload))
    def all(self, kind):
        with self.connect() as c: rows=c.execute("SELECT payload FROM records WHERE entity_type=?",(kind,)).fetchall()
        return [json.loads(x[0]) for x in rows]
    def get(self, kind, entity_id):
        with self.connect() as c: row=c.execute("SELECT payload FROM records WHERE entity_type=? AND entity_id=?",(kind,entity_id)).fetchone()
        return json.loads(row[0]) if row else None
    def audit(self, actor, action, target):
        from datetime import datetime, timezone
        c=self.connect()
        try:
            with c:
                c.execute("INSERT INTO audit(actor_id,action,target_id,created_at) VALUES(?,?,?,?)",
                          (actor,action,target,datetime.now(timezone.utc).isoformat()))
        finally:
            c.close()
    @staticmethod
    def _encode(v):
        if isinstance(v, datetime): return {"__datetime__":v.isoformat()}
        if isinstance(v, Decimal): return {"__decimal__":str(v)}
        if isinstance(v, Enum): return v.value
        raise TypeError(type(v).__name__)

"""
Idea Factory - Backend
FastAPI后端，管理idea的收集、评估、筛选和展示。
"""
import json
import sqlite3
import os
from datetime import datetime, timezone, timedelta
from contextlib import contextmanager
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional

os.environ.setdefault('TZ', 'Asia/Shanghai')

app = FastAPI(title="Idea Factory", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'ideas.db')

# ============ DB ============

def get_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn

def init_db():
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS ideas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            problem TEXT,
            solution TEXT,
            tech_approach TEXT,
            ref_links TEXT,
            estimated_hours INTEGER,
            status TEXT DEFAULT 'candidate',
            feasibility INTEGER,
            market_potential INTEGER,
            competition INTEGER,
            tech_match INTEGER,
            innovation INTEGER,
            total_score REAL,
            source_url TEXT,
            source_platform TEXT,
            collected_at TEXT,
            evaluated_at TEXT,
            pushed_at TEXT,
            is_favorite INTEGER DEFAULT 0,
            notes TEXT,
            created_at TEXT DEFAULT (datetime('now', 'localtime')),
            updated_at TEXT DEFAULT (datetime('now', 'localtime'))
        );
        CREATE TABLE IF NOT EXISTS collects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_platform TEXT,
            source_url TEXT,
            raw_content TEXT,
            idea_id INTEGER,
            collected_at TEXT DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY(idea_id) REFERENCES ideas(id)
        );
    """)
    conn.commit()
    conn.close()

init_db()

@contextmanager
def db_conn():
    conn = get_db()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()

# ============ Models ============

class IdeaCreate(BaseModel):
    title: str
    description: str
    problem: Optional[str] = None
    solution: Optional[str] = None
    tech_approach: Optional[str] = None
    references: Optional[str] = None
    estimated_hours: Optional[int] = None
    source_url: Optional[str] = None
    source_platform: Optional[str] = None

class IdeaRate(BaseModel):
    feasibility: Optional[int] = None
    market_potential: Optional[int] = None
    competition: Optional[int] = None
    tech_match: Optional[int] = None
    innovation: Optional[int] = None

class CollectRecord(BaseModel):
    source_platform: str
    source_url: str
    raw_content: str
    idea_id: Optional[int] = None

# ============ APIs ============

@app.get("/api/ideas")
def list_ideas(
    status: Optional[str] = None,
    min_score: Optional[float] = None,
    is_favorite: Optional[bool] = None,
    limit: int = Query(default=50, le=200),
    offset: int = 0
):
    with db_conn() as conn:
        query = "SELECT * FROM ideas WHERE 1=1"
        params = []
        if status:
            query += " AND status = ?"
            params.append(status)
        if min_score is not None:
            query += " AND total_score >= ?"
            params.append(min_score)
        if is_favorite is not None:
            query += " AND is_favorite = ?"
            params.append(1 if is_favorite else 0)
        query += " ORDER BY total_score DESC NULLS LAST, created_at DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        rows = conn.execute(query, params).fetchall()
        total = conn.execute("SELECT COUNT(*) FROM ideas").fetchone()[0]
        return {"ideas": [dict(r) for r in rows], "total": total}

@app.get("/api/ideas/stats")
def idea_stats():
    with db_conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM ideas").fetchone()[0]
        pushed = conn.execute("SELECT COUNT(*) FROM ideas WHERE status='pushed'").fetchone()[0]
        fav = conn.execute("SELECT COUNT(*) FROM ideas WHERE is_favorite=1").fetchone()[0]
        avg = conn.execute("SELECT AVG(total_score) FROM ideas WHERE total_score IS NOT NULL").fetchone()[0]
        return {"total": total, "pushed": pushed, "favorites": fav, "avg_score": round(avg, 2) if avg else 0}

@app.get("/api/ideas/{idea_id}")
def get_idea(idea_id: int):
    with db_conn() as conn:
        row = conn.execute("SELECT * FROM ideas WHERE id = ?", (idea_id,)).fetchone()
        if not row:
            raise HTTPException(404)
        return dict(row)

@app.post("/api/ideas")
def create_idea(data: IdeaCreate):
    with db_conn() as conn:
        conn.execute(
            """INSERT INTO ideas (title, description, problem, solution, tech_approach,
               references, estimated_hours, source_url, source_platform, status)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (data.title, data.description, data.problem, data.solution, data.tech_approach,
             data.references, data.estimated_hours, data.source_url, data.source_platform, 'candidate')
        )
        idea_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        return {"id": idea_id, "message": "created"}

@app.post("/api/ideas/{idea_id}/rate")
def rate_idea(idea_id: int, data: IdeaRate):
    with db_conn() as conn:
        row = conn.execute("SELECT * FROM ideas WHERE id = ?", (idea_id,)).fetchone()
        if not row:
            raise HTTPException(404)
        existing = dict(row)
        f = data.feasibility if data.feasibility is not None else existing['feasibility']
        m = data.market_potential if data.market_potential is not None else existing['market_potential']
        c = data.competition if data.competition is not None else existing['competition']
        t = data.tech_match if data.tech_match is not None else existing['tech_match']
        i = data.innovation if data.innovation is not None else existing['innovation']
        scores = [x for x in [f, m, c, t, i] if x is not None]
        total = round(sum(scores) / len(scores), 2) if scores else None
        conn.execute(
            """UPDATE ideas SET feasibility=?, market_potential=?, competition=?, tech_match=?,
               innovation=?, total_score=?, evaluated_at=datetime('now','localtime'),
               updated_at=datetime('now','localtime') WHERE id=?""",
            (f, m, c, t, i, total, idea_id)
        )
        return {"total_score": total}

@app.post("/api/ideas/{idea_id}/favorite")
def toggle_favorite(idea_id: int):
    with db_conn() as conn:
        row = conn.execute("SELECT is_favorite FROM ideas WHERE id = ?", (idea_id,)).fetchone()
        if not row:
            raise HTTPException(404)
        new_val = 0 if row['is_favorite'] else 1
        conn.execute("UPDATE ideas SET is_favorite=?, updated_at=datetime('now','localtime') WHERE id=?", (new_val, idea_id))
        return {"is_favorite": bool(new_val)}

@app.get("/api/collects")
def list_collects(limit: int = 50):
    with db_conn() as conn:
        rows = conn.execute("SELECT * FROM collects ORDER BY collected_at DESC LIMIT ?", (limit,)).fetchall()
        return {"collects": [dict(r) for r in rows]}

@app.get("/api/collects/stats")
def collect_stats():
    with db_conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM collects").fetchone()[0]
        with_idea = conn.execute("SELECT COUNT(*) FROM collects WHERE idea_id IS NOT NULL").fetchone()[0]
        platforms = conn.execute("SELECT source_platform, COUNT(*) as cnt FROM collects GROUP BY source_platform").fetchall()
        return {"total": total, "with_idea": with_idea, "platforms": [dict(r) for r in platforms]}

@app.post("/api/run/collect")
def manual_collect():
    """手动触发收集"""
    return {"message": "手动收集应由AI Agent通过脚本执行，请使用scripts/collect.py"}

@app.post("/api/run/select")
def manual_select():
    """手动触发筛选"""
    return {"message": "手动筛选应由AI Agent通过脚本执行，请使用scripts/select.py"}

@app.get("/health")
def health():
    return {"status": "ok", "service": "idea-factory"}

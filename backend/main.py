"""
Idea Factory - Backend v1.1
FastAPI后端，管理idea的收集、评估、筛选和展示。
"""
import json
import sqlite3
import os
from datetime import datetime
from contextlib import contextmanager
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional

os.environ.setdefault('TZ', 'Asia/Shanghai')

app = FastAPI(title="Idea Factory", version="1.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'ideas.db')

VALID_STATUSES = {'candidate', 'pushed', 'doing', 'done', 'shelved', 'abandoned'}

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
        CREATE TABLE IF NOT EXISTS daily_picks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            idea_id INTEGER,
            pick_date TEXT NOT NULL,
            brief_text TEXT,
            created_at TEXT DEFAULT (datetime('now', 'localtime')),
            FOREIGN KEY(idea_id) REFERENCES ideas(id)
        );
        CREATE UNIQUE INDEX IF NOT EXISTS idx_daily_pick ON daily_picks(pick_date, idea_id);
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
    ref_links: Optional[str] = None
    estimated_hours: Optional[int] = None
    source_url: Optional[str] = None
    source_platform: Optional[str] = None

class IdeaUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    problem: Optional[str] = None
    solution: Optional[str] = None
    tech_approach: Optional[str] = None
    ref_links: Optional[str] = None
    estimated_hours: Optional[int] = None
    notes: Optional[str] = None

class IdeaRate(BaseModel):
    feasibility: Optional[int] = None
    market_potential: Optional[int] = None
    competition: Optional[int] = None
    tech_match: Optional[int] = None
    innovation: Optional[int] = None

class StatusChange(BaseModel):
    status: str
    notes: Optional[str] = None

# ============ Ideas CRUD ============

@app.get("/api/ideas")
def list_ideas(
    status: Optional[str] = None,
    min_score: Optional[float] = None,
    is_favorite: Optional[bool] = None,
    search: Optional[str] = None,
    sort: str = "score",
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
        if search:
            query += " AND (title LIKE ? OR description LIKE ? OR problem LIKE ? OR solution LIKE ?)"
            params.extend([f"%{search}%"] * 4)
        
        order_map = {
            "score": "total_score DESC NULLS LAST, created_at DESC",
            "newest": "created_at DESC",
            "oldest": "created_at ASC",
            "hours_asc": "estimated_hours ASC NULLS LAST",
        }
        query += f" ORDER BY {order_map.get(sort, order_map['score'])} LIMIT ? OFFSET ?"
        params.extend([limit, offset])
        
        rows = conn.execute(query, params).fetchall()
        
        # Total count (without limit/offset)
        count_query = "SELECT COUNT(*) FROM ideas WHERE 1=1"
        count_params = params[:-2] if params else []
        # Rebuild count query with same filters
        count_query = "SELECT COUNT(*) FROM ideas WHERE 1=1"
        cp = []
        if status:
            count_query += " AND status = ?"
            cp.append(status)
        if min_score is not None:
            count_query += " AND total_score >= ?"
            cp.append(min_score)
        if is_favorite is not None:
            count_query += " AND is_favorite = ?"
            cp.append(1 if is_favorite else 0)
        if search:
            count_query += " AND (title LIKE ? OR description LIKE ? OR problem LIKE ? OR solution LIKE ?)"
            cp.extend([f"%{search}%"] * 4)
        total = conn.execute(count_query, cp).fetchone()[0]
        
        return {"ideas": [dict(r) for r in rows], "total": total}

@app.get("/api/ideas/stats")
def idea_stats():
    with db_conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM ideas").fetchone()[0]
        candidate = conn.execute("SELECT COUNT(*) FROM ideas WHERE status='candidate'").fetchone()[0]
        pushed = conn.execute("SELECT COUNT(*) FROM ideas WHERE status='pushed'").fetchone()[0]
        doing = conn.execute("SELECT COUNT(*) FROM ideas WHERE status='doing'").fetchone()[0]
        done = conn.execute("SELECT COUNT(*) FROM ideas WHERE status='done'").fetchone()[0]
        fav = conn.execute("SELECT COUNT(*) FROM ideas WHERE is_favorite=1").fetchone()[0]
        avg = conn.execute("SELECT AVG(total_score) FROM ideas WHERE total_score IS NOT NULL").fetchone()[0]
        # Collect stats
        total_collects = conn.execute("SELECT COUNT(*) FROM collects").fetchone()[0]
        # Daily pick count
        pick_count = conn.execute("SELECT COUNT(DISTINCT pick_date) FROM daily_picks").fetchone()[0]
        return {
            "total": total, "candidate": candidate, "pushed": pushed,
            "doing": doing, "done": done, "favorites": fav,
            "avg_score": round(avg, 2) if avg else 0,
            "total_collects": total_collects, "days_of_picks": pick_count
        }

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
               ref_links, estimated_hours, source_url, source_platform, status)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (data.title, data.description, data.problem, data.solution, data.tech_approach,
             data.ref_links, data.estimated_hours, data.source_url, data.source_platform, 'candidate')
        )
        idea_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        return {"id": idea_id, "message": "created"}

@app.put("/api/ideas/{idea_id}")
def update_idea(idea_id: int, data: IdeaUpdate):
    with db_conn() as conn:
        row = conn.execute("SELECT * FROM ideas WHERE id = ?", (idea_id,)).fetchone()
        if not row:
            raise HTTPException(404)
        fields = data.model_dump(exclude_none=True)
        if not fields:
            return {"message": "no changes"}
        sets = ", ".join(f"{k}=?, updated_at=datetime('now','localtime')" for k in fields)
        conn.execute(f"UPDATE ideas SET {sets} WHERE id=?", list(fields.values()) + [idea_id])
        return {"message": "updated"}

@app.delete("/api/ideas/{idea_id}")
def delete_idea(idea_id: int):
    with db_conn() as conn:
        row = conn.execute("SELECT * FROM ideas WHERE id = ?", (idea_id,)).fetchone()
        if not row:
            raise HTTPException(404)
        conn.execute("DELETE FROM ideas WHERE id=?", (idea_id,))
        return {"message": "deleted"}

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

@app.post("/api/ideas/{idea_id}/status")
def change_status(idea_id: int, data: StatusChange):
    if data.status not in VALID_STATUSES:
        raise HTTPException(400, f"Invalid status. Must be one of: {VALID_STATUSES}")
    with db_conn() as conn:
        row = conn.execute("SELECT * FROM ideas WHERE id = ?", (idea_id,)).fetchone()
        if not row:
            raise HTTPException(404)
        extra = ""
        params = [data.status, idea_id]
        if data.status == 'pushed':
            extra = ", pushed_at=datetime('now','localtime')"
        elif data.status == 'doing':
            extra = ", pushed_at=NULL"
        conn.execute(
            f"UPDATE ideas SET status=?, updated_at=datetime('now','localtime') {extra} WHERE id=?",
            params
        )
        return {"status": data.status}

@app.post("/api/ideas/{idea_id}/favorite")
def toggle_favorite(idea_id: int):
    with db_conn() as conn:
        row = conn.execute("SELECT is_favorite FROM ideas WHERE id = ?", (idea_id,)).fetchone()
        if not row:
            raise HTTPException(404)
        new_val = 0 if row['is_favorite'] else 1
        conn.execute("UPDATE ideas SET is_favorite=?, updated_at=datetime('now','localtime') WHERE id=?", (new_val, idea_id))
        return {"is_favorite": bool(new_val)}

# ============ Daily Picks ============

@app.get("/api/picks")
def list_picks(limit: int = 30):
    with db_conn() as conn:
        rows = conn.execute("""
            SELECT dp.*, i.title, i.description, i.total_score, i.problem, i.solution,
                   i.tech_approach, i.ref_links, i.estimated_hours, i.feasibility, i.market_potential,
                   i.competition, i.tech_match, i.innovation
            FROM daily_picks dp JOIN ideas i ON dp.idea_id = i.id
            ORDER BY dp.pick_date DESC, dp.id DESC LIMIT ?
        """, (limit,)).fetchall()
        return {"picks": [dict(r) for r in rows]}

@app.get("/api/picks/today")
def today_pick():
    with db_conn() as conn:
        today = datetime.now().strftime('%Y-%m-%d')
        rows = conn.execute("""
            SELECT dp.*, i.title, i.description, i.total_score, i.problem, i.solution,
                   i.tech_approach, i.ref_links, i.estimated_hours, i.feasibility, i.market_potential,
                   i.competition, i.tech_match, i.innovation
            FROM daily_picks dp JOIN ideas i ON dp.idea_id = i.id
            WHERE dp.pick_date = ?
            ORDER BY dp.id
        """, (today,)).fetchall()
        return {"date": today, "picks": [dict(r) for r in rows]}

@app.post("/api/picks")
def create_pick(idea_ids: list[int]):
    today = datetime.now().strftime('%Y-%m-%d')
    with db_conn() as conn:
        created = []
        for iid in idea_ids:
            # Check not already picked today
            existing = conn.execute("SELECT id FROM daily_picks WHERE pick_date=? AND idea_id=?", (today, iid)).fetchone()
            if not existing:
                conn.execute("INSERT INTO daily_picks (idea_id, pick_date) VALUES (?,?)", (iid, today))
                created.append(iid)
        return {"date": today, "picked": created, "skipped": [i for i in idea_ids if i not in created]}

# ============ Collects ============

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

@app.get("/health")
def health():
    return {"status": "ok", "service": "idea-factory", "version": "1.1.0"}

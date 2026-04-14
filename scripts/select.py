#!/usr/bin/env python3
"""
Idea筛选脚本 - 每天选出最值得做的3个idea
由cron每天7:30调用，或AI Agent手动调用
"""
import sys
import os
import sqlite3
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'ideas.db')

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def get_top_ideas(n=3):
    """获取未推送的、已评估的、分数最高的n个idea"""
    conn = get_db()
    rows = conn.execute("""
        SELECT * FROM ideas 
        WHERE status = 'candidate' AND total_score IS NOT NULL
        ORDER BY total_score DESC 
        LIMIT ?
    """, (n,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def mark_as_pushed(idea_ids):
    conn = get_db()
    for iid in idea_ids:
        conn.execute(
            "UPDATE ideas SET status='pushed', pushed_at=datetime('now','localtime') WHERE id=?",
            (iid,)
        )
    conn.commit()
    conn.close()

def format_daily_brief(ideas):
    """格式化每日推荐消息"""
    if not ideas:
        return "今天候选池暂时没有足够已评估的idea，继续收集中..."
    
    lines = [f"💡 **每日Idea推荐** ({datetime.now().strftime('%m-%d')})\n"]
    for i, idea in enumerate(ideas, 1):
        score = idea['total_score'] or 0
        lines.append(f"**{i}. {idea['title']}** (综合分: {score}/5)")
        lines.append(f"📝 {idea['description']}")
        if idea['problem']:
            lines.append(f"🎯 痛点: {idea['problem']}")
        if idea['solution']:
            lines.append(f"💡 方案: {idea['solution']}")
        if idea['tech_approach']:
            lines.append(f"🔧 技术: {idea['tech_approach']}")
        if idea['estimated_hours']:
            lines.append(f"⏱ 预估工时: {idea['estimated_hours']}h")
        if idea['source_url']:
            lines.append(f"🔗 参考: {idea['source_url']}")
        lines.append("")
    lines.append(f"📊 候选池统计: 共X个idea待评估")
    return "\n".join(lines)

if __name__ == "__main__":
    ideas = get_top_ideas(3)
    brief = format_daily_brief(ideas)
    print(brief)
    
    if ideas:
        ids = [i['id'] for i in ideas]
        mark_as_pushed(ids)
        print(f"\n[已标记 {len(ids)} 个idea为已推送]")

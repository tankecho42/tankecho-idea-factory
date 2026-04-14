#!/usr/bin/env python3
"""
Idea收集脚本 - 通过搜索互联网收集应用创意灵感
由cron或AI Agent调用，每次产出1-3个候选idea写入数据库
"""
import sys
import os
import json
import sqlite3
import random
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))

DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'ideas.db')

# 搜索查询模板 - 轮换使用避免重复
SEARCH_QUERIES = [
    # 独立开发者/副业项目
    "indie hacker project ideas 2025 2026",
    "solo developer profitable side project",
    "one person startup success stories",
    "micro saas ideas for solo developers",
    # 痛点/需求
    "painful problems that need better software solutions",
    "annoying daily tasks that should be automated",
    "reddit complaints about missing apps",
    "most requested app features that don't exist",
    # 技术趋势
    "new AI powered app ideas 2026",
    "LLM application ideas for small teams",
    "AI agent use cases for consumers",
    "edge AI mobile app opportunities",
    # 平台机会
    "iOS app store gaps underserved categories",
    "web app ideas no one has built",
    "niche SaaS market opportunities",
    "developer tools that don't exist yet",
]

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def save_collect(platform, url, content, idea_id=None):
    conn = get_db()
    conn.execute(
        "INSERT INTO collects (source_platform, source_url, raw_content, idea_id) VALUES (?,?,?,?)",
        (platform, url, content, idea_id)
    )
    conn.commit()
    conn.close()

def save_idea(title, description, source_url=None, source_platform=None):
    conn = get_db()
    conn.execute(
        """INSERT INTO ideas (title, description, source_url, source_platform, status)
           VALUES (?,?,?,?, 'candidate')""",
        (title, description, source_url, source_platform)
    )
    idea_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    conn.commit()
    conn.close()
    return idea_id

if __name__ == "__main__":
    """
    此脚本设计为由AI Agent调用，而非独立运行。
    AI Agent应：
    1. 从SEARCH_QUERIES中选取查询
    2. 使用web_search工具搜索
    3. 分析搜索结果，提炼idea
    4. 调用save_idea()写入数据库
    5. 调用save_collect()记录来源
    
    如果独立运行，输出使用说明。
    """
    print("Idea Collect Script")
    print("=" * 40)
    print("此脚本由AI Agent驱动执行。")
    print("Agent应使用web_search搜索，然后调用save_idea/save_collect写入数据库。")
    print(f"\n数据库: {DB_PATH}")
    print(f"搜索查询模板数量: {len(SEARCH_QUERIES)}")
    
    conn = get_db()
    total = conn.execute("SELECT COUNT(*) FROM ideas").fetchone()[0]
    conn.close()
    print(f"当前ideas总数: {total}")

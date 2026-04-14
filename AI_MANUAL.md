# AI_MANUAL.md - tankecho-idea-factory

Idea工厂：AI辅助应用创意生成、评估、筛选和管理系统。

- **后端**: FastAPI `http://localhost:30008` (v1.1.0)
- **Web**: Vue 3 `http://localhost:20008`
- **数据库**: SQLite (`data/ideas.db`)

## 系统架构

三阶段流水线：**收集 → 评估 → 筛选**

### 1. 收集（AI Agent驱动）
- AI Agent每4小时搜索互联网（HN/PH/V2EX/Reddit/技术博客/公众号）
- 分析搜索结果，提炼有价值的idea
- 通过后端API写入候选池，记录来源

### 2. 评估
- 每个idea从5个维度打分（1-5）：
  - 技术可行性、市场潜力、竞争程度（少=高分）、技术匹配、创新度
- 自动计算综合分

### 3. 筛选
- 每天8:00前选出综合分最高的3个
- 生成brief推送给Tank
- 通过daily_picks表记录

## API 概览

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/ideas` | 列表（支持search/status/sort/min_score/is_favorite筛选） |
| POST | `/api/ideas` | 创建idea |
| GET | `/api/ideas/{id}` | 详情 |
| PUT | `/api/ideas/{id}` | 更新 |
| DELETE | `/api/ideas/{id}` | 删除 |
| POST | `/api/ideas/{id}/rate` | 评分（5维） |
| POST | `/api/ideas/{id}/status` | 状态变更 |
| POST | `/api/ideas/{id}/favorite` | 收藏切换 |
| GET | `/api/ideas/stats` | 统计 |
| GET/POST | `/api/picks` | 每日推荐 |
| GET | `/api/picks/today` | 今日推荐 |

## Idea状态流转
`candidate` → `pushed` → `doing` → `done` / `shelved`

## Web界面功能
- 每日推荐、候选池、收藏三个视图
- 搜索、状态筛选、排序、最低分过滤
- 添加新idea表单
- 状态管理下拉菜单
- 详情弹窗（评分可视化条、技术方案、参考链接）
- 响应式设计

## 注意事项
- 前端通过`http://localhost:30008`访问API（端口20008→30008）
- ideas表的`ref_links`字段名是因为references是SQLite保留字
- 任务板任务ID: 19998402c950

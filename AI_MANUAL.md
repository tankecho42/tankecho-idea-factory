# AI_MANUAL.md - tankecho-idea-factory

Idea工厂：AI辅助应用创意生成、评估和筛选系统。

- 后端: FastAPI `http://localhost:30008`
- Web: React `http://localhost:20008`
- 数据库: SQLite (`data/ideas.db`)

## 系统架构

三阶段流水线：收集 → 评估 → 筛选

### 1. 收集阶段 (scripts/collect.py)
- 通过cron定期运行（每4小时），搜索技术趋势、产品论坛、独立开发者案例
- 来源：Hacker News、Product Hunt、V2EX、Reddit r/SideProject、技术博客
- 每次收集产出1-3个候选idea，存入候选池
- 每个候选记录：原始描述、来源URL、来源平台、发现时间

### 2. 评估阶段 (scripts/evaluate.py)
- 对每个候选idea进行多维度评估
- 评估维度：
  - 技术可行性 (1-5): 单人全栈能做吗
  - 市场潜力 (1-5): 有真实需求吗
  - 竞争程度 (1-5): 竞品多不多（少=高分）
  - 技术匹配度 (1-5): 和Tank技能栈(Web/iOS/全栈)匹配
  - 创新度 (1-5): 有没有新意
  - 工时预估 (小时): 单人完成需要多久
- 评估结果写回数据库

### 3. 筛选阶段 (scripts/select.py)
- 每天早上8:00运行，从候选池中选出综合分最高的3个
- 生成idea brief：问题描述、解决方案、技术方案、参考产品、工时预估
- 通过飞书消息推送给Tank
- 选出的idea标记为"已推送"，不重复推送

## API 端点

### Ideas
- `GET /api/ideas` — 列出所有ideas（支持 `?status=candidate&min_score=3.5` 筛选）
- `POST /api/ideas` — 手动添加idea
- `GET /api/ideas/{id}` — 获取详情
- `POST /api/ideas/{id}/rate` — 给idea评分
- `POST /api/ideas/{id}/favorite` — 收藏
- `GET /api/ideas/stats` — 统计：总数、已推送、已收藏、平均分

### 收集记录
- `GET /api/collects` — 收集历史
- `GET /api/collects/stats` — 收集统计

### 手动触发
- `POST /api/run/collect` — 手动触发一次收集
- `POST /api/run/evaluate` — 手动触发评估
- `POST /api/run/select` — 手动触发筛选

## Cron 任务
- `0 */4 * * *` — 收集（每4小时）
- `30 7 * * *` — 评估+筛选（每天7:30，8点前推送）

## Web 界面
- 候选池列表：瀑布流展示，按分数排序
- 每日推荐：展示今天推送的3个idea
- 筛选：按状态、分数、标签、时间
- 详情页：完整brief + 来源链接 + 评分

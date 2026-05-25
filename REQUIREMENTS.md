# LangGraph Travel Planner — 需求文档

## 项目概述

基于 **LangGraph 多智能体** 的 AI 旅行规划助手。用户输入出发地、目的地、天数、日期等需求后，系统自动调用高德地图 API 获取天气、景点、美食、交通路线等真实数据，由大模型（Qwen）整合生成完整的每日行程方案。

**技术栈**：FastAPI + LangGraph + LangChain + Qwen（阿里云百炼）+ 高德开放平台 + Vue 3 + SQLite + Docker

---

## 功能需求

### 1. 需求识别与补全（Supervisor Agent）

- 用户自然语言输入（如"从上海到南京玩三天，5.20出发"）
- 自动提取 5 项必填信息：**出发地、目的地、天数、出发日期、返回日期**
- 自动提取可选信息：预算、人数、偏好、出发时间、结束时间
- 必填信息缺失时，明确提示用户补充
- 必填信息完整后，展示摘要让用户确认

### 2. 并行数据采集（Phase 1 — 4 Worker 并行）

| Agent | 数据来源 | 功能 |
|-------|---------|------|
| 天气 Agent | 高德天气 API | 查询目的地天气预报，含穿衣建议 |
| 景点 Agent | 高德 POI 搜索 API | 根据偏好推荐 3-5 个值得去的景点 |
| 美食 Agent | 高德 POI 搜索 API | 推荐 3-5 家本地特色餐厅 |
| 城际交通 Agent | LLM 常识推理 | 推荐出发地→目的地的交通方式（高铁/飞机/自驾） |

### 3. 路线规划（Phase 2 — Route Agent）

- 对景点列表逐一地理编码
- 计算相邻景点间的真实公共交通路线（高德公交路径规划 API）
- 输出每条路线的公交/地铁线路名、耗时、步行距离、费用

### 4. 方案生成（Planner Agent）

调用 Qwen 大模型整合所有数据，生成结构化 JSON：
- 方案标题 & 副标题
- 每日行程（上午/中午/下午/晚上，含景点间交通方式）
- 预算明细（交通、住宿、餐饮、门票、其他、总计）
- 温馨提示（天气穿衣、必备物品、注意事项）

### 5. 人工审核（Review Workflow）

- 方案生成后进入审核状态，等待用户确认
- 支持**确认继续**（自动生成最终方案）
- 支持**拒绝/修改**（重新提交需求）
- 审核状态持久化到 SQLite，服务重启不丢失

### 6. 实时流式推送（SSE）

- 所有 Agent 执行步骤通过 Server-Sent Events 实时推送到前端
- 前端展示：步骤进度条、中间结果、最终方案卡片

### 7. 历史方案管理

- 已确认方案自动存入 SQLite
- 支持列表查看、详情查看、删除
- RESTful API：`GET /api/plans`、`GET /api/plans/:id`、`DELETE /api/plans/:id`

---

## 系统架构

```
用户浏览器 (Vue 3)
    │  SSE / REST
    ▼
Nginx (反向代理)
    │  /api/* → backend:8000
    ▼
FastAPI 后端
    ├── POST /api/chat/stream         # 对话流式入口
    ├── POST /api/travel/prepare      # 需求预处理
    ├── POST /api/travel/plan/stream  # 方案生成流式入口
    ├── POST /api/review/confirm      # 确认审核
    ├── POST /api/review/resume/stream # 恢复审核(流式)
    ├── POST /api/review/reject       # 拒绝审核
    ├── GET  /api/plans               # 历史方案列表
    ├── GET  /api/plans/:id           # 方案详情
    └── DELETE /api/plans/:id         # 删除方案
    │
    ├── LangGraph Workflow
    │   ├── Supervisor → Phase 1 并行扇出
    │   ├── Phase 1: Weather | Attraction | Food | Transport
    │   ├── Phase 2: Route Agent（依赖 Phase 1 景点结果）
    │   ├── Collect Results → Planner → Format Output
    │   └── MemorySaver（checkpoint / interrupt / resume）
    │
    ├── 高德开放平台 API
    │   ├── 天气查询
    │   ├── 地理编码
    │   ├── POI 搜索（景点/美食）
    │   └── 公交/驾车路径规划
    │
    └── SQLite 持久化
        ├── sessions 表
        ├── reviews 表
        └── plans 表
```

---

## 环境变量

| 变量 | 说明 | 是否必填 |
|------|------|----------|
| `DASHSCOPE_API_KEY` | 阿里云百炼 API Key（Qwen 模型） | **必填** |
| `DASHSCOPE_BASE_URL` | 百炼 API 地址 | 有默认值 |
| `QWEN_MODEL` | 默认模型名称 | `qwen-max-latest` |
| `AMAP_API_KEY` | 高德开放平台 API Key | **必填** |
| `AMAP_WEATHER_API_KEY` | 高德天气 API Key | **必填** |
| `BACKEND_CORS_ORIGINS` | 前端跨域地址 | `http://localhost:5173` |
| `FASTAPI_HOST` | 后端监听地址 | `0.0.0.0` |
| `FASTAPI_PORT` | 后端监听端口 | `8000` |

---

## 启动方式

### Docker Compose（推荐）

```bash
# 1. 复制环境变量文件并填入真实 API Key
cp .env.example .env

# 2. 启动
docker-compose up -d

# 3. 访问 http://localhost:5173
```

### 本地开发

```bash
# 后端
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000

# 前端
cd frontend
npm install
npm run dev
```

---

## 依赖项

### 后端（Python）

- **fastapi** — Web 框架
- **uvicorn** — ASGI 服务器
- **langgraph** — 多 Agent 状态图 & checkpoint
- **langchain** — Agent 创建
- **langchain-openai** — Qwen LLM（OpenAI 兼容接口）
- **httpx** — 高德 API 调用
- **pydantic** — 数据模型
- **python-dotenv** — 环境变量管理

### 前端（Node.js）

- Vue 3 + Vite
- Vue Router
- Pinia（状态管理）
- Axios（HTTP 请求）

### 外部服务

- 阿里云百炼（DashScope）— Qwen 大模型
- 高德开放平台 — 天气、地理编码、POI、路径规划

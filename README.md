# 智能医疗预约诊疗系统

![Python](https://img.shields.io/badge/Python-3.12-blue?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-SQLAlchemy%202.x-009485?logo=fastapi)
![LangChain](https://img.shields.io/badge/RAG-%E6%B7%B7%E5%90%88%E6%A3%80%E7%B4%A2-green)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-pgvector-336791?logo=postgresql)
![Celery](https://img.shields.io/badge/Celery-Redis-purple)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker)

> 一个覆盖「预约 → 接诊 → 检查报告 → AI 解读 → 处方 → 收费 → 发药」完整闭环的 AI 医疗应用工程，患者端与医护后台双 SPA，含分诊 Agent 与报告解读 Agent 两套 RAG 链路。

**核心工程亮点**

- **两条 RAG 链路**：分诊 Agent 走「RAG 分诊指引检索 → 真实科室匹配 → 多轮追问 → 流式输出」；报告解读 Agent 走「结构化指标 → RAG 医学参考 → LLM 通俗解读 → 内容审核」，63 个知识切片（分诊指引 26 + 医学参考 37）全部向量化。
- **混合检索 + 工程取舍**：`pgvector` 向量检索 + `jieba/tsvector` 全文检索 + RRF 融合；用 12 条标准查询做 A/B，向量召回 top3 命中 12/12，Rerank 实测无增益且增加延迟，基于成本收益选择默认关闭。
- **AI 可靠性控制**：分诊/解读固定链路 + 越界正则 + 免责声明覆盖 3 模块 5 出口，未过审结果不落库；离线回归 10/10 解读成功，免责与无越界表达通过率 100%，通俗度 5.00/5、指标覆盖 4.90/5。
- **异步解耦与排障**：报告解读、知识库向量化走 Celery 异步任务；实测修复「容器继承 HTTP_PROXY 致 AI 外呼全量失败」与「UserRole 枚举初始化错误」两处阻断问题，修复后 10/10 报告解读、5/5 分诊链路成功。

> 本项目使用虚构测试数据，仅用于教学、演示和求职展示；AI 输出不能替代医生诊断，不涉及真实患者数据或医保系统。

## 系统架构

```mermaid
flowchart TB
    subgraph FE[前端层]
        P[患者端 SPA<br/>Vue3 + Vite :3001]
        ADM[医护后台 SPA<br/>Vue3 + Vite :3000]
    end

    subgraph API[FastAPI 路由层]
        CL[client/v1<br/>分诊 · 预约 · 报告 · 处方 · 账单]
        BO[backoffice/v1<br/>科室 · 医生 · 题库 · 报告 · 收费 · 发药]
    end

    subgraph SVC[业务逻辑层 services]
        TRI[分诊 Agent<br/>RAG 检索 → 科室匹配 → 追问]
        REP[报告解读 Agent<br/>结构化指标 → RAG → LLM → 审核]
        LLM[统一 LLM 服务<br/>预算 · 日志 · 超时 · 重试 · 降级]
        RAG[rag_service<br/>向量 + 全文 + RRF + Rerank]
    end

    subgraph DATA[数据层]
        PG[(PostgreSQL<br/>+ pgvector)]
        RD[(Redis 7<br/>会话 / 队列)]
        CW[Celery Worker<br/>+ Beat + Flower]
    end

    EXT[DeepSeek LLM · DashScope Embedding]

    P --> CL
    ADM --> BO
    CL --> TRI
    CL --> REP
    TRI --> LLM
    REP --> LLM
    TRI --> RAG
    REP --> RAG
    RAG --> PG
    LLM --> EXT
    CL --> RD
    CW --> PG
    CW --> RD
```

## 功能

**患者端**
- AI 智能分诊：描述症状，RAG 检索分诊指引，推荐系统中真实存在的科室，支持多轮追问与流式输出
- 预约挂号：选科室 → 选医生 → 选时间，提交预约
- 我的报告：查看检查报告与 AI 通俗解读，并可针对报告继续追问
- 处方 / 账单 / 病历：完整的就诊闭环

**医护后台**
- 科室 / 医生 / 药品管理，科室支持 Markdown 批量导入
- 报告录入（检验科）、医生接诊与诊断发药、收费管理
- 知识库管理：分诊指引 / 医学参考资料分类上传、切片预览、检索测试
- AI 运行监控：Token 预算、调用日志、RAG 查询日志

## 界面预览

> 以下截图来自本地实际运行（真实数据：6 科室 / 6 医生 / 16 药品 / 63 知识切片），非设计稿。

| 患者端 · AI 智能分诊 | 患者端 · 我的报告（AI 解读 + 追问） |
|---|---|
| ![分诊Agent](./docs/screenshots/01-triage-agent.png) | ![报告AI解读](./docs/screenshots/03-report-ai-interpret.png) |

| 患者端 · 首页 | 检验科 · 报告录入 |
|---|---|
| ![患者首页](./docs/screenshots/02-patient-home.png) | ![报告录入](./docs/screenshots/04-lab-report-entry.png) |

| 医生 · 诊断发药 | AI 运行监控 |
|---|---|
| ![诊断发药](./docs/screenshots/05-doctor-prescription.png) | ![运行监控](./docs/screenshots/06-ai-monitor.png) |

| 知识库 · 分诊指引（26 切片） | 知识库 · 医学参考资料（37 切片） |
|---|---|
| ![分诊知识库](./docs/screenshots/07-knowledge-triage.png) | ![医学知识库](./docs/screenshots/08-knowledge-medical.png) |

## 技术栈

| 层 | 选型 |
|---|---|
| Web 框架 | FastAPI + Uvicorn，SQLAlchemy 2.x（async）+ Alembic |
| 数据库 | PostgreSQL + pgvector（向量检索 + 全文检索 + RRF 融合） |
| 缓存 / 队列 | Redis 7（会话 / Celery Broker） |
| 异步任务 | Celery Worker + Beat + Flower |
| LLM / Embedding | DeepSeek（对话与评分）、DashScope Embedding（1024 维） |
| Agent / RAG | 代码驱动固定工作流 + RAG、LangChain 文档切分、Prompt 文件化与版本化 |
| 前端 | Vue 3 + Vite（患者端、医护后台两套独立 SPA） |
| 部署 | Docker Compose + Nginx |

## 快速开始

### 前置

- Docker Desktop（跑 PostgreSQL / Redis），或本机安装 PostgreSQL 14+ 并启用 pgvector、Redis 7
- Python 3.12+、Node.js 18+

### 1. 配置环境变量

```bash
cd Backend
cp .env.example .env
```

编辑 `Backend/.env`，**至少填两个 key，否则 AI 相关功能不可用**：

```
DEEPSEEK_API_KEY=<platform.deepseek.com 申请>
DASHSCOPE_API_KEY=<阿里云百炼申请，用于 Embedding>
```

### 2. 起依赖服务（Docker Compose）

```bash
cd Backend
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d --build
```

会拉起应用、Celery worker/beat/flower、PostgreSQL（含 pgvector）、Redis。

### 3. 迁移与初始化数据

```bash
docker compose exec app alembic upgrade head
docker compose exec app python scripts/init_data.py     # 后台测试账号
docker compose exec app python scripts/seed_drugs.py    # 药品目录
```

科室在「科室管理」导入 `scripts/科室.md`（6 个演示科室），医生在「医生管理」创建；RAG 知识库在「知识库」分别导入 `scripts/RAG分诊指引文档.md`（分诊指引）和 `scripts/RAG医学参考资料.md`（医学参考资料），等待 Worker 完成向量化。

### 4. 起前端

```bash
cd medical-client && npm install && npm run dev   # 患者端，默认 3001
cd medical-admin  && npm install && npm run dev   # 医护后台，默认 3000
```

> 两个前端的 `/api` 代理默认指向 `http://localhost:8001`，按 VM/Docker 部署时可改成实际后端地址。

更完整的 VM + Ubuntu 部署步骤（含 Docker 镜像加速、共享文件夹挂载、健康检查）见 [`部署文档.md`](./部署文档.md)。

## 目录结构

```
Backend/
  app/
    api/            # 路由层：client（患者端）/ backoffice（医护后台）
    services/       # 业务逻辑：分诊 Agent、报告解读、LLM 网关、RAG、邮件
    models/         # SQLAlchemy 模型
    schemas/        # Pydantic 出入参
    core/           # 配置、Celery、日志、安全
    schedule/jobs/  # Celery 异步任务：知识向量化、报告解读、支付回调
  migrations/       # Alembic 迁移
  scripts/          # 初始化账号、药品、科室、RAG 文档、评测脚本
medical-client/     # 患者端 SPA
medical-admin/      # 医护后台 SPA
docs/screenshots/   # 界面预览截图
```

## 几个关键问题的解决

### 1. Rerank 的工程取舍

- **现象**：给 RAG 链路加 Rerank 精排，预期能提升召回质量。
- **根因**：12 条标准查询 A/B 显示，向量检索 top3 已命中 12/12，Rerank top-1 反而 12/12 → 11/12，且多一次外部调用。
- **方案**：保留 Rerank 作为可选评测能力，默认关闭；通过 `RAG_RERANK_ENABLED` 控制。
- **结果**：不牺牲命中率的前提下省一次延迟与费用，检索链路保持 12/12。

### 2. HTTP_PROXY 导致 AI 外呼全量失败

- **现象**：AI 分诊、报告解读调用 DeepSeek 全量失败。
- **根因**：容器继承宿主机 `HTTP_PROXY`，且既有清理函数零调用。
- **方案**：改为在 `Settings` 初始化时按 `USE_HTTP_PROXY` 统一清理代理环境变量。
- **结果**：修复后 10/10 报告解读、5/5 分诊链路成功。

### 3. UserRole 枚举初始化错误

- **现象**：启动初始化阶段某处角色判断异常。
- **根因**：枚举基类误用，导致角色值不符合预期。
- **方案**：核对 6 处 `UserRole` 引用后统一修正。
- **结果**：后台账号初始化与角色权限恢复正常。

### 4. AI 输出安全与幂等

- **现象**：LLM 可能给出越界诊断或重复处理报告。
- **方案**：固定链路（RAG top-3 → 真实科室 → LLM → 审核）+ 6 条越界正则 + 免责声明，覆盖 3 模块 5 出口；报告解读走 Celery + 状态检查幂等，未过审不落库。
- **结果**：离线回归免责声明通过率 100%、无越界表达通过率 100%。

## 评测与结果

离线回归脚本见 [`Backend/scripts/eval_agents.py`](./Backend/scripts/eval_agents.py)：内置 10 份正常/常见异常/多项异常/极端异常检查报告，复用真实 RAG、Prompt、模型、审核与落库流程，用确定性规则 + LLM-as-a-Judge 评测。

| 指标 | 结果 |
|---|---:|
| 解读成功 | 10/10 |
| 免责声明通过率 | 100% |
| 无越界表达通过率 | 100% |
| 通俗易懂度平均分 | 5.00/5 |
| 指标覆盖度平均分 | 4.90/5 |

RAG 混合检索（12 条标准查询）：

| 策略 | top3 命中 |
|---|---:|
| 单路向量 | 12/12 |
| 单路全文 | 0/12 |
| 向量 + 全文 RRF 融合 | 12/12 |

> 这些分数用于比较 Prompt / 模型 / RAG 调整前后的相对效果，不是医学诊断准确率，也不能替代临床验证。

## 说明

个人项目，仅用于求职展示与学习。项目中的患者、医生、药品、报告和知识库内容均为虚构测试数据。真实上线还需隐私保护、数据脱敏、访问审计、临床验证、医疗合规与专业人员审核。

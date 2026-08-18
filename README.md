# IPCompass：可核验的知识产权智能服务系统

IPCompass 是依据论文《IPCompass: An Intelligent Service-Scheduling System for Intellectual Property Practice》搭建的本地可运行工程实现。系统覆盖论文中的三类场景：IP 智能检索、版权卫士、IP 管家，并把“检索—重排—生成—引用校验—人工反馈”做成可测试的 FastAPI 服务。

默认模式不需要模型或法律数据库密钥，可用于界面演示、流程开发和自动化测试；配置 Qwen/DeepSeek 等 OpenAI-compatible 模型与已授权的北大法宝 MCP Token 后，可接入真实生成和实时法律数据。系统不会伪造北大法宝返回结果，也不把演示节选冒充完整现行法律。

> 本项目是法律信息检索和风险提示工具，不构成法律意见。真实案件必须核验完整事实、法律时效、官方原文和数据库授权范围。

## 1. 实现范围

| 能力 | 当前实现 | 无外部密钥能否运行 | 生产环境说明 |
| --- | --- | --- | --- |
| 三模块自动路由 | 关键词、用户角色和人工指定路由 | 是 | 可替换为模型分类器 |
| 私有知识库 RAG | SQLite 文档库、法律分块、本地哈希向量、词法/权威性重排 | 是 | 建议替换 BGE-M3 + bge-reranker-v2-m3 + 向量库 |
| 法律法规/案例检索 | 本地官方来源语料 + 北大法宝 MCP 适配器 | 本地语料可用 | 实时数据需要开通对应 MCP 服务和 Token |
| 证据约束生成 | Qwen/DeepSeek/OpenAI-compatible；无模型时使用确定性证据模板 | 是 | 温度 0.1，输出必须含 `[n]` 引用 |
| 引用核验 | 检查引用编号、实质性结论引用覆盖率；失败自动降级 | 是 | 关键法律结论仍需人工复核 |
| 案件材料解析 | PDF/TXT/MD；抽取案号、法院、审级、日期、案由、当事人、诉请、争点、裁判结果和法条 | 是 | 扫描 PDF 需在上传前 OCR；规则抽取不补造字段 |
| 版权风险报告 | 根据授权、用途、商业性、来源和改编情况评分，并联动 RAG 证据 | 是 | 分数是可解释的初筛，不是侵权概率 |
| 企业 IP 管家 | 资产 CRUD、商标/专利/版权等期限台账、缴费/到期扫描、分级去重提醒 | 是 | 官方权利状态仍需数据库或官方系统核验 |
| 人工反馈 | 保存评分、正确性、评论和汇总 | 是 | 可接入后台审核和持续优化流程 |
| 60 题评测 | 25 道法规/案例、20 道版权风险、15 道企业合规；输出路由、引用、证据命中指标 | 是 | 评测题是工程基线，正式论文复现实验需专家标注金标准 |

## 2. 架构

```text
用户 / Web / API
       │
       ├── 案件文件解析 ──> 结构化案件摘要
       │
       └── 场景路由
            ├── IP 智能检索
            ├── 版权卫士
            └── IP 管家
                  │
        本地知识库召回 20 条 + 可选北大法宝 MCP
                  │
        二阶段打分 / 阈值过滤 / 保留 5 条
                  │
        Qwen/DeepSeek 或确定性证据模板
                  │
        引用编号与结论覆盖校验
                  │
        答案 + 证据链 + 置信度 + 不确定性提示
```

关键实现文件：

- `app/pipeline.py`：路由、检索、外部证据、生成和校验主链。
- `app/store.py`：文档、分块、资产、提醒和反馈的 SQLite 持久化。
- `app/case_analysis.py`：案件材料文本提取与结构化规则。
- `app/services.py`：版权风险评分和企业期限监测。
- `app/external.py`：北大法宝 Streamable HTTP/JSON-RPC MCP 适配器。
- `app/evaluation.py`：60 题评测执行器。
- `data/evaluation_60.json`：25/20/15 分布的工程评测集。

## 3. 快速启动

### 3.1 Windows 一键启动

要求 Python 3.11 或更高版本：

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\run.ps1
```

脚本首次执行会创建 `.venv` 并安装依赖。随后访问：

- Web 页面：<http://127.0.0.1:8765>
- Swagger API：<http://127.0.0.1:8765/docs>
- 健康检查：<http://127.0.0.1:8765/api/health>

端口被占用时：

```powershell
$env:IPCOMPASS_PORT = "9000"
.\run.ps1
```

### 3.2 Linux/macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
python -m uvicorn app.main:app --host 127.0.0.1 --port 8765 --reload
```

### 3.3 Docker

```bash
docker compose up --build
```

Docker 对外端口为 `8765`，SQLite 数据存入具名卷 `ipcompass-data`。停止容器不会删除数据。

## 4. 环境配置

复制示例文件，任何 Token 都只能放在 `.env`，不要提交到 Git：

```powershell
Copy-Item .env.example .env
```

### 4.1 Qwen、DeepSeek 或其他生成模型

接口需兼容 OpenAI `/chat/completions`：

```dotenv
IPCOMPASS_LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
IPCOMPASS_LLM_API_KEY=替换为你的模型密钥
IPCOMPASS_LLM_MODEL=qwen-plus
```

也可填写 DeepSeek、Ollama、vLLM 等兼容服务。没有填写 `IPCOMPASS_LLM_BASE_URL` 时，系统使用证据模板；模型返回无引用、越界引用或引用覆盖不足时，也会自动降级。

### 4.2 北大法宝 MCP

先在北大法宝控制台创建 Token，并开通需要的服务。官方当前提供法规语义检索和案例语义检索等独立 MCP Server；Token 通过 `Authorization: Bearer ...` 传递。参考[北大法宝 MCP 接入指南](https://mcp.pkulaw.com/docs?doc=mcp-integration)和[认证说明](https://mcp.pkulaw.com/docs?doc=authentication)。

```dotenv
IPCOMPASS_PKULAW_ACCESS_TOKEN=替换为控制台生成的Token
IPCOMPASS_PKULAW_LAW_URL=https://apim-gateway.pkulaw.com/mcp-law-search-service
IPCOMPASS_PKULAW_CASE_URL=https://apim-gateway.pkulaw.com/mcp-case-search-service
IPCOMPASS_PKULAW_LAW_TOOL=search_article
IPCOMPASS_PKULAW_CASE_TOOL=search_case
IPCOMPASS_PKULAW_QUERY_ARG=query
```

注意：

1. 只保留已开通且确实需要的 URL，空 URL 不会调用，适合控制免费额度。
2. 不同服务版本的工具名或参数名可能不同，应以控制台 Playground 的 `tools/list`/调用示例为准，并调整 `*_TOOL` 和 `*_QUERY_ARG`。
3. 当前一次查询最多调用一个法规服务和一个案例服务；外部请求失败时静默回退到本地知识库，并在健康状态和调试字段中显示连接状态。
4. Token 绝不能写入源码、README、截图或 GitHub 仓库。

### 4.3 检索参数

```dotenv
IPCOMPASS_RECALL_LIMIT=20
IPCOMPASS_RERANK_LIMIT=5
IPCOMPASS_SCORE_THRESHOLD=0.45
```

阈值越高，拒答更多但弱相关证据更少。修改参数后应重新执行 60 题评测，不应直接套用论文中的性能数字。

## 5. API 使用

### 5.1 综合检索

```powershell
$body = @{
  query = "别人未经许可转载我的摄影作品怎么办？"
  user_role = "creator"
} | ConvertTo-Json
Invoke-RestMethod http://127.0.0.1:8765/api/query -Method Post -ContentType "application/json" -Body $body
```

响应包含 `route`、`answer`、`citations`、`confidence`、`uncertainty_notice`、耗时和 `debug.verification`。`citations[].verified=true` 仅表示该引用来自本次已接纳证据且编号合法，不表示法院或人工专家已确认其适用于具体案件。

### 5.2 上传知识库文件

```powershell
curl.exe -X POST http://127.0.0.1:8765/api/ingest/file -F "file=@C:\docs\内部指引.pdf"
```

支持 UTF-8 TXT、Markdown 和带文本层的 PDF，单文件上限 15 MB。扫描版 PDF 需先 OCR。通过 `/api/ingest/text` 可同时提交 `source_url`、`legal_domain`、`effective_level`、`applicable_module` 和 `locator` 等元数据。

### 5.3 案件材料解析

```powershell
curl.exe -X POST http://127.0.0.1:8765/api/cases/analyze -F "file=@C:\docs\判决书.pdf"
```

无法可靠识别的字段返回 `null` 或空数组，并列入 `missing_information`。系统不会根据常识补造案号、当事人或裁判结果。

### 5.4 版权风险初筛

```powershell
$body = @{
  work_type = "image"
  intended_use = "复制到商品海报并公开发布"
  source = "某社交平台账号"
  authorization_status = "unauthorized"
  commercial_use = $true
  modifications = "裁剪并添加品牌文案"
  publication_scope = "电商平台和线下门店"
} | ConvertTo-Json
Invoke-RestMethod http://127.0.0.1:8765/api/copyright/assess -Method Post -ContentType "application/json" -Body $body
```

返回 0–100 的可解释规则分数、低/中/高风险等级、风险因子、行动建议和独立法律证据链。它不是统计学侵权概率。

### 5.5 企业资产与提醒

创建资产：

```powershell
$body = @{
  name = "核心品牌商标"
  asset_type = "trademark"
  registration_number = "示例编号"
  owner = "示例公司"
  status = "active"
  expiration_date = "2027-02-01"
  responsible_person = "法务部"
} | ConvertTo-Json
Invoke-RestMethod http://127.0.0.1:8765/api/assets -Method Post -ContentType "application/json" -Body $body
```

执行期限扫描：

```powershell
Invoke-RestMethod http://127.0.0.1:8765/api/assets/monitor/run -Method Post
```

监测范围是未来 180 天：91–180 天为信息、31–90 天为警告、30 天以内或逾期为严重。同一资产、提醒类型和到期日只生成一次。生产环境可用 Windows 任务计划程序、cron 或 CI 定时调用该端点。

### 5.6 人工反馈

```powershell
$body = @{ request_id = "查询返回的request_id"; rating = 4; correct = $true; comment = "法条相关，需补案例" } | ConvertTo-Json
Invoke-RestMethod http://127.0.0.1:8765/api/feedback -Method Post -ContentType "application/json" -Body $body
```

## 6. 完整 API 清单

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| GET | `/api/health` | 数据量、模型模式、北大法宝状态 |
| POST | `/api/query` | 三模块路由、RAG、生成与引用校验 |
| GET | `/api/documents` | 列出知识库文档 |
| POST | `/api/ingest/text` | 结构化文本入库 |
| POST | `/api/ingest/file` | PDF/TXT/MD 入库 |
| POST | `/api/cases/analyze` | 案件文件结构化解析 |
| POST | `/api/copyright/assess` | 版权风险报告 |
| POST/GET | `/api/assets` | 新建/列出资产 |
| GET/PATCH/DELETE | `/api/assets/{id}` | 查看、更新、删除资产 |
| POST | `/api/assets/monitor/run` | 执行期限扫描 |
| GET | `/api/alerts` | 查询提醒，可按 `asset_id` 过滤 |
| POST | `/api/alerts/{id}/acknowledge` | 确认提醒 |
| POST | `/api/feedback` | 写入人工反馈 |
| GET | `/api/feedback/summary` | 反馈汇总 |
| POST | `/api/evaluation/run` | 执行内置 60 题评测 |
| POST | `/api/reseed` | 重置演示知识库，会删除已有知识库文档 |

## 7. 测试与评测

### 7.1 单元测试

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

测试覆盖路由、拒答、文档召回、案件抽取、版权风险、提醒幂等和 60 题分布。

### 7.2 60 题评测

```powershell
.\.venv\Scripts\python.exe scripts\run_evaluation.py
```

或调用 `POST /api/evaluation/run`。输出：

- `route_accuracy`：实际路由与预期模块的一致率。
- `citation_validity`：引用编号与已接纳证据是否一致。
- `evidence_hit_rate`：前 5 条证据是否包含预设关键词。
- `unsupported_conclusion_rate`：存在证据时，实质性结论引用覆盖低于 80% 的比例。

评测文件不是论文作者提供的原始测试集，也没有冒充专家金标准。要形成可发表结果，应由知识产权律师双人标注期望法条、案例和结论，再报告 Precision@5、Recall@20、引用正确率及标注者一致性。

## 8. 与论文的符合程度

| 论文目标 | 符合情况 | 差异或边界 |
| --- | --- | --- |
| 三类用户场景和服务调度 | 已实现 | 本地采用确定性路由，可替换模型分类器 |
| 私有库 + 权威外部法律数据 | 已实现接口 | 外部效果取决于用户开通的北大法宝服务和额度 |
| Embedding + Rerank 两阶段检索 | 结构与参数已实现 | 默认是零密钥哈希向量/混合打分，不等于论文中的 BGE 模型 |
| 来源可追溯和幻觉控制 | 已实现 | 引用校验不等于法律适用性专家审查 |
| 文件案件分析 | 已实现本地规则版 | 复杂扫描件、表格和长文需要 OCR/模型增强 |
| 创作者风险报告 | 已实现 | 风险评分为工程规则，不应解释为预测概率 |
| 企业资产监测和提醒 | 已实现 | 不会在无授权接口时声称已查询官方状态 |
| 用户反馈与评测 | 已实现框架和 60 题 | 不复刻论文未公开的私有语料和数值结果 |

结论：代码实现了论文描述的完整业务闭环和可替换工程接口；“完全复现论文实验结果”目前不能诚实保证，因为论文没有公开 Dify DSL、全部语料、专家标注和真实接口协议/凭据。配置同等级模型、完整授权语料并完成专家评测后，可以进一步接近论文的生产形态。

## 9. 生产部署检查表

1. 使用反向代理启用 HTTPS、身份认证、速率限制和审计日志；当前演示 API 默认无登录保护。
2. 把 `.env` 和数据库放在受控目录，不上传案件原件、个人信息、Token 或商业秘密到公共仓库。
3. 对上传文件做病毒扫描、OCR 隔离、格式白名单和保留期限管理。
4. 将 SQLite 替换为 PostgreSQL/pgvector、Qdrant 或 Milvus，并建立备份恢复策略。
5. 为法规保存发文机关、效力层级、发布日期、施行日期、失效日期和官方 URL，定期更新。
6. 对高风险/低置信结果强制人工复核，保存检索版本和审核结论。
7. 评测通过后再调整阈值；不要为了提高回答率而关闭拒答或引用门槛。

## 10. GitHub 发布

GitHub 已停止使用账号密码进行 Git 操作。应通过 GitHub OAuth、GitHub CLI 浏览器登录或最小权限 Token 发布，绝不能把账号密码写入命令、远程 URL 或仓库。安全发布示例：

```powershell
git init
git add .
git commit -m "feat: implement IPCompass local platform"
gh auth login --web
gh repo create ipcompass --private --source . --remote origin --push
```

建议首次先创建私有仓库，检查 `.env`、案件材料和数据库均未进入提交后，再决定是否公开。

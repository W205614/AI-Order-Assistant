# agent-service

FastAPI 提供两套对话协议。[校园助手](app/agent/campus/__init__.py) 使用有轮次上限的工具调用循环，固定目的校区、地址与履约方式，由 Java 核验跨店服务范围。[原单店助手](app/agent/graph.py) 使用 LangGraph 编排，固定当前商户。顾客身份和截止时间均来自 Java。模型没有订单确认、支付或取消执行权限。

## 能力

- 原单店对话提供精确菜名与加减数量的确定性购物车 Router；FAQ 按关键词与标题双字组检索，支付、退款和通知等回答根据 Java 注入的当前能力重新生成。
- 模型推荐、读取偏好、明确授权后保存偏好、创建和修改待确认草稿。
- 查询本人在当前商户的订单，准备待本人点击的取消确认，记录有冷却时间的催单。
- 校园协议支持跨店搜索、预算组合、优惠查询、本人购物车准备、真实报价与结算查询；近期对话按顾客、校区、地址和履约方式隔离。
- 支付模式、处理中／未知／退款状态和履约说明与 Java 查询一致；历史模拟订单保留模拟标识，到账与送达状态取自对应业务记录或渠道查询。
- 工具参数白名单、商户与身份校验、过敏原硬校验、全程预算和资源限制。

## 启动

在项目根目录从源码构建并启动完整环境。此命令会启动数据服务并执行迁移。使用已发布镜像请按[首次镜像启动](../docs/distribution.md#首次镜像启动)操作。

```powershell
$env:APP_REVISION = git rev-parse HEAD
.\start.ps1 -Build
```

单独开发 Agent 时，先激活专用 Python 3.13 环境，在项目根目录执行以下命令。原生 Windows 会根据锁文件中的平台标记跳过 uvloop。

```powershell
cd agent-service
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
python -m pip install -r requirements.txt -r requirements.lock.txt
python -m pip check
```

也可在 `agent-service/` 执行 `conda env create -f environment.yml`，再执行 `conda activate ai-order-agent`。[environment.yml](environment.yml) 会安装相同的两份依赖文件。更新已有环境时，在该环境中执行上面的安装和检查命令。

首次使用时从 `.env.example` 复制出 `.env`，替换其中的两个密钥占位符。`AGENT_INTERNAL_API_KEY` 与网关保持一致，`MONITORING_API_KEY` 使用独立随机值，两者至少 32 个字符。`JAVA_BASE_URL` 默认 `http://localhost:9090`。模型配置 `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL` 是可选的。无模型时原单店对话仍可使用符合条件的 FAQ 与确定性 Router，校园自然语言对话会降级。页面普通点餐和 Java 预算组合查询不依赖模型。缺少可信能力快照时，FAQ 明确说明能力尚未核验。

配置完成后执行 `python -m uvicorn app.main:app --host 127.0.0.1 --port 8800`。使用上述 Conda 环境时也可选用 Windows 的 [run-agent.bat](run-agent.bat) 或 Linux/macOS 的 [run-agent.sh](run-agent.sh)。这些脚本不启动 Java、MySQL 或 Redis，完整部署见[运维指南](../docs/operations.md)。

默认单进程总并发 8，原单店每商户 2，校园每顾客并发 2（`AGENT_CAMPUS_USER_CONCURRENT`）。请求预算 35 秒，默认最多 5 轮（`AGENT_MAX_ITERATIONS`），每次模型调用的默认输出上限为 2048 token（`LLM_MAX_OUTPUT_TOKENS`）。内存并发限额按进程生效，多 worker 或多副本需要另行设计全局准入。

每请求最大保守预算 48000 单位。首次模型调用先预留整份预算，退出时按本轮各次模型调用的 UTF-8 请求字节数与输出预留之和结算，退回未使用部分；超时或失败的已发起调用也计入消耗。原单店日额度由 `AGENT_MERCHANT_DAILY_TOKENS` 控制（每商户默认 2000000），校园平台共享日额度独立由 `AGENT_CAMPUS_DAILY_TOKENS` 控制（默认 2000000），按 UTC 日分桶。跨午夜请求在原预留桶结算，不能用一个顾客的额度绕过平台上限。

Compose 使用单机 Redis 原子共享额度和用户频率限制；额度键保持兼容旧版本余额，每次预留附独立收据实现幂等结算，不要求迁移或清空额度。额度后端故障时在模型发起前拒绝；退出结算故障保留保守预留并增加 `agent_quota_settlement_failures_total`，不覆盖已完成的业务结果。进程异常退出也可能留下当天未退预留，需要根据告警核查，而不能直接把共享额度清零。配置取值约束见 `app/config.py`。

`modelUsage` 仅在供应商返回 usage 时提供累计 `inputTokens`、`outputTokens`、`modelCalls`。保守预算、提供商 token 和真实账单是三种不同口径；缺失 usage 不表示免费或零消耗。

两个聊天入口都按请求记录完成、降级、拒绝和异常。校园工具失败时返回 `degraded`，不会标成 `completed`。`/stats` 和 `/metrics` 从进程内数据聚合，不读取审计磁盘：`agent_chats_total`、`agent_chat_failures_total` 为本进程累计计数，重启归零；延迟、路由、工具和完成率基于最近 10000 条事件窗口，`sampledChats` 给出窗口大小。脱敏日志仍按大小轮转保存供审计。磁盘满、权限或轮转故障会增加 `agent_audit_write_failures_total`，不遮蔽业务响应，也不阻断指标抓取。

## 内部接口

| 路径 | 行为 |
|---|---|
| `GET /health` | 进程存活 |
| `GET /ready` | 需要 `X-Agent-Internal-Key`。使用 Redis 限流时检查连接，模型是否已配置由 `modelConfigured` 单独表示 |
| `GET /stats` | `X-Agent-Internal-Key` 保护的脱敏统计 |
| `GET /metrics` | 独立 `MONITORING_API_KEY`，请求头 `X-Monitoring-Key`；不能使用业务密钥 |
| `POST /chat` | 共享密钥、用户、商户、截止时间一致性校验 |
| `POST /campus-chat` | 固定顾客及校园履约上下文，编排受限跨店工具 |

两个对话接口均由 Java 网关调用。请求头 `X-Agent-Internal-Key` 用于内部认证，`X-Agent-User-Id` 和 `X-Agent-Deadline` 分别与请求体的 `userId` 和 `deadlineEpochMs`（毫秒时间戳）一致。`X-Agent-Merchant-Id` 在 `/chat` 中与 `merchantId` 一致，在 `/campus-chat` 中固定为 `0`，表示校园平台范围。

浏览器登录成功后，Java 通过 HttpOnly Cookie 保存会话 JWT，顾客使用 `ao_user`，管理端使用 `ao_staff`。登录响应的 JSON 不含 JWT。Agent 回调需要顾客身份的 Java 接口时，通过 `Authorization` 请求头传递凭证。

对话响应为非流式。`executionEvents` 展示执行进度，不包含模型推理过程。校园协议及工具授权范围见[校园业务说明](../docs/campus-commerce.md#ai-与权限)。

## 工具边界

`list_menu`、`query_orders`、`get_order_detail` 只查询当前商户。`get_food_preferences` / `update_food_preferences` 操作用户长期偏好；临时约束、历史和草稿按用户与商户隔离。`update_order_draft` 必须携带读取到的版本，冲突重新读取。`cancel_order` 仅生成待确认操作，顾客点击后由 Java 校验状态并处理取消及库存，退款由对应资金模式的支付域执行。`remind_order` 记录持久事件并提醒商户页面，每六十秒最多一次。

工具执行前和 Java 回调入口均检查截止时间。菜单、FAQ、历史和用户消息都是不可信文本，不赋予工具权限。页面选菜与交易不依赖 Agent 可用性。

## 验证

在 `agent-service` 目录、已安装锁定依赖的环境内运行：

```powershell
python -m unittest discover -s tests -v
python -m compileall -q app tests evals
python evals/run_faq_eval.py --iterations 100
```

Windows 也可选用 [run-tests.bat](run-tests.bat)，它固定使用 `ai-order-agent` Conda 环境。

`test_stability_accounting.py` 的普通用例只使用内存或桩，不访问模型。其 Redis 原子并发与幂等结算用例仅在设置 `AGENT_TEST_REDIS_URL` 时运行；这个地址必须指向临时、可销毁的专用 Redis，禁止使用日常部署的数据服务。用例使用独立测试键前缀，不清空整个数据库。

FAQ 固定集含 39 条样本、11 类 FAQ 和 6 条无答案问题。报告分别保存 FAQ 结果与本机内存检索延迟。网关、真实模型和首 token 延迟使用对应的业务与模型评测。

原单店真实模型评测使用 `evals/run_live_eval.py --runs 3`。先启动 Java 和 Agent，准备测试账号和商户，再配置 `EVAL_USERNAME`（默认 `demo`）、测试账号的 `EVAL_PASSWORD` 与 `EVAL_MERCHANT_ID`。脚本通过 Cookie 和 CSRF 验证用户流程。

校园评测在项目根目录通过 `scripts/run-campus-eval.py` 执行，覆盖 12 个场景并记录 Java 业务断言、提供商用量、时延和 Redis 账本。常规 CI 使用固定响应，真实提供商评测在指定隔离环境中按当次授权执行。 [评测步骤](../docs/operations.md#真实模型验收) · [校园模型对照](https://github.com/WangJinyangX/AI-Order-Assistant/blob/95400251ecafcd4e439b1a849326f120407c36e6/docs/verification/2026-12-10-campus-agent-evaluation.md)

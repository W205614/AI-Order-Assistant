# 部署、验证与运维指南

功能、架构及页面预览见 [项目 README](../README.md)。本文保留配置、隔离验证和恢复操作，具体验收数据以各版本报告为准。

真实微信支付、短信、OSS、高德、云数据库/缓存及告警投递见[试运营服务接入指南](integrations.md)。云环境单独配置备份。若本地存在 `backups/.backup-disabled`，启动脚本会跳过默认目录的备份。

## 启动与配置

根目录只保留一个默认 Compose 入口，其他文件按场景覆盖；所有命令均须先指定根文件，挂载路径相对根目录解析。

| 文件 | 使用场景 |
|---|---|
| `docker-compose.yml` | Java、Agent、MySQL、Redis、Prometheus 五个常驻服务，加一次性 `migrate`；后台备份按需启用 |
| `deploy/compose/isolated.yml` | 四个常驻服务加一次性迁移，19090 端口，清空模型密钥 |
| `deploy/compose/demo.yml` | 接在隔离覆盖后使用，独立演示 19092 端口，由 `scripts/start-demo.ps1` 管理私有配置与 API 初始化 |
| `deploy/compose/public.yml` | 日常部署增加 Caddy，六个常驻服务加一次性迁移，关闭网关直连并启用 HTTPS Cookie |
| `deploy/compose/model-eval.yml` | 在隔离配置后显式启用真实提供商，仅用于付费验收 |

`python scripts/check-compose.py` 仅验证上述配置与隔离边界，不启动容器或调用模型。隔离环境默认四个常驻服务及一次性迁移，不启动备份和监控；显式启用 `operations` profile 后增加备份和监控，备份使用该测试项目的专属卷，监控不发布宿主端口。

Windows 构建前先运行 `$env:APP_REVISION = git rev-parse HEAD`，再使用 `.\start.ps1 -Build`，避免 `.env` 中历史版本号覆盖本次镜像身份；该设置不修改私密配置文件。脚本创建或补全本地 `.env`，保留已有密钥，并配置仅限 `ai_order_assistant.*` 的应用账号。没有 `backups/.backup-disabled` 时，启动应用前仍执行一次数据库备份；存在该本机标记时跳过。日常五服务不包含后台备份容器，自动循环需另行显式启用。升级需要保留恢复能力时，应先确认 Docker 可用并成功完成备份。

Linux 或 CI 可复制 `.env.example`，填写随机密钥后启动：

```bash
APP_REVISION="$(git rev-parse HEAD)" docker compose -p ai-order-assistant -f docker-compose.yml up --build -d --wait
```

全新数据库由 MySQL 容器创建应用与迁移账号；已有卷升级必须在启动新版网关前执行 [provision-db-user.ps1](../scripts/provision-db-user.ps1)，Windows 的 `start.ps1` 已包含该步骤。Linux 升级需将两份密码以 UTF-8 十六进制设置为 `@application_password`、`@migration_password`，再以数据库管理员执行 [provision-users.sql](../deploy/mysql/provision-users.sql)，不要直接执行未设置变量的 SQL。应用账号只有业务库 DML 权限，独立迁移账号按需拥有该库 DDL；迁移完成即退出，网关不接收迁移密码。需要恢复保障时先备份；没有本机停用标记时，Linux 部署需手动生成一次有效备份后再进行完整运维巡检。不要对来源未知的旧结构直接开启 Flyway baseline。

| 配置 | 用途 |
|---|---|
| `MYSQL_ROOT_PASSWORD`、`DB_APP_PASSWORD`、`DB_MIGRATION_PASSWORD` | 数据库管理、业务 DML 与一次性迁移账号；各用独立密码 |
| `REDIS_GATEWAY_PASSWORD`、`REDIS_AGENT_PASSWORD` | Redis 命名 ACL 用户，默认匿名用户关闭；各限自己的业务键与命令 |
| `JWT_USER_SECRET`、`JWT_ADMIN_SECRET`、`AGENT_INTERNAL_API_KEY` | 顾客/管理会话签名与内部调用认证 |
| `MONITORING_API_KEY` | 独立监控密钥，通过 `X-Monitoring-Key` 访问两端指标，不能调用业务接口 |
| `DEMO_CUSTOMER_PASSWORD`、`DEMO_OWNER_PASSWORD` | 全新演示账号密码及旧公开弱密码升级目标，至少 12 位 |
| `PLATFORM_ADMIN_USERNAME`、`PLATFORM_ADMIN_PASSWORD` | 平台管理账号，启动脚本生成本地密码 |
| `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL` | 可选模型提供商；不配置密钥仍可普通点餐 |
| `DEMO_SEED_ENABLED` | 本地演示种子，公网须关闭 |
| `COOKIE_SECURE`、`APP_DOMAIN` | HTTPS Cookie 和公网域名 |
| `BACKUP_EXTRA_DIRECTORY` | 可选的额外备份专用目录；留空不复制，不填写云凭据 |

完整配置模板见 [.env.example](../.env.example) 和 [Agent 配置](../agent-service/app/config.py)。修改 `.env` 后重新运行 `.\start.ps1`；应用代码变化使用 `-Build` 重建。

使用相同项目名及配置文件查看服务、日志或停止服务：

```powershell
docker compose -p ai-order-assistant -f docker-compose.yml ps
docker compose -p ai-order-assistant -f docker-compose.yml logs --tail 100 gateway agent
docker compose -p ai-order-assistant -f docker-compose.yml stop
```

## 宿主源码开发

源码 Docker 路线见[README](../README.md#快速开始)，应用镜像首次启动与不可变摘要升级见[应用分发](distribution.md)。以下用于需要断点调试的 Windows 开发环境，需要 JDK 21、Maven、Python 3.13 和 Docker 提供的独享 MySQL。页面由 Java 同源提供，无需启动独立的 npm 开发服务器。该路线使用 Java 内存缓存与 Agent 内存限流。Redis 行为需要在完整部署中验证。

在**全新开发副本**的根目录准备独立配置和仅本机数据端口，确认13306、9090、8800未占用。不要对日常目录、已有业务卷套用此初始化。

```powershell
New-Item -ItemType Directory -Force .local/development | Out-Null
.\scripts\initialize-env.ps1 -EnvPath .local/development/.env
@'
services:
  mysql:
    ports: ["127.0.0.1:13306:3306"]
'@ | Set-Content .local/development/ports.yml -Encoding utf8
$env:APP_REVISION = git rev-parse HEAD
docker compose --env-file .local/development/.env -p ai-order-development -f docker-compose.yml -f .local/development/ports.yml build mysql
docker compose --env-file .local/development/.env -p ai-order-development -f docker-compose.yml -f .local/development/ports.yml up -d --wait mysql
```

MySQL 首次初始化生成业务账号和独立迁移账号。将这份**私有开发配置**导入当前 PowerShell 进程（不导入 MySQL root 密码），构建并运行仓库已有的一次性迁移入口：

```powershell
Get-Content .local/development/.env | ForEach-Object {
    if ($_ -match '^([A-Z_]+)=(.*)$' -and $matches[1] -ne 'MYSQL_ROOT_PASSWORD') {
        [Environment]::SetEnvironmentVariable($matches[1], $matches[2], 'Process')
    }
}
$env:DB_URL = 'jdbc:mysql://127.0.0.1:13306/ai_order_assistant?useUnicode=true&characterEncoding=utf8&useSSL=false&serverTimezone=Asia/Shanghai&allowPublicKeyRetrieval=true'
mvn -B -ntp -DskipTests package -f java-gateway/pom.xml
if ($LASTEXITCODE -ne 0) { throw 'Java build failed' }
java "-Dloader.main=com.ai.assistant.config.DatabaseMigration" -cp java-gateway/target/assistant-gateway-0.3.1.jar org.springframework.boot.loader.launch.PropertiesLauncher
if ($LASTEXITCODE -ne 0) { throw 'Database migration failed' }
$env:DB_USERNAME = 'ai_order_app'
$env:DB_PASSWORD = $env:DB_APP_PASSWORD
Remove-Item Env:DB_MIGRATION_PASSWORD
$env:SPRING_FLYWAY_ENABLED = 'false'
$env:AI_INTERNAL_API_KEY = $env:AGENT_INTERNAL_API_KEY
$env:AI_AGENT_BASE_URL = 'http://127.0.0.1:8800'
$env:CACHE_TYPE = 'simple'
$env:AI_ADMISSION_REDIS_ENABLED = 'false'
mvn -f java-gateway/pom.xml spring-boot:run
```

上面的 `-DskipTests` 只服务宿主开发构建，相关测试见 [CONTRIBUTING](../CONTRIBUTING.md)。Java 进程使用上述显式导入的配置。迁移凭据只给一次性进程，HTTP 应用使用 DML 账号。JAR 文件名对应 v0.3.1 源码，修改应用版本时同步核对构建名称。

在另一个 PowerShell 窗口、同一开发副本根目录为 Agent 准备专属 Python 3.13 环境。仅从同一私有开发配置设置内部认证及监控密钥，不复制日常`.env`：

```powershell
python -m venv .local/development/venv
Get-Content .local/development/.env | ForEach-Object {
    if ($_ -match '^(AGENT_INTERNAL_API_KEY|MONITORING_API_KEY)=(.*)$') {
        [Environment]::SetEnvironmentVariable($matches[1], $matches[2], 'Process')
    }
}
$env:JAVA_BASE_URL = 'http://127.0.0.1:9090'
$env:LLM_API_KEY = ''
$env:RATE_LIMIT_BACKEND = 'memory'
$env:PYTHON_DOTENV_DISABLED = '1'
.\.local\development\venv\Scripts\python.exe -m pip install -r agent-service/requirements.txt -r agent-service/requirements.lock.txt
Push-Location agent-service
..\.local\development\venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8800
Pop-Location
```

Agent的AGENT_INTERNAL_API_KEY必须与Java的AI_INTERNAL_API_KEY相同，MONITORING_API_KEY独立且至少32字符。锁文件通过平台标记在原生 Windows 排除 uvloop，Uvicorn 使用可用的事件循环。上述配置禁用 dotenv 自动寻找其他配置，模型 key 为空；仅命令行设置AGENT_PORT不会改变uvicorn端口，使用`--port`。需要Redis回归时配置独享Redis及明确的地址/ACL凭据，不能把内存模式当Redis行为已验证。

打开`http://127.0.0.1:9090/campus/`，全新演示账号的密码仍在这份开发配置中。结束时停止两个前台进程，再用同一Compose文件、项目名和env执行`stop mysql`，保留开发数据。Linux源码完整体验优先使用已给出的Docker流程；宿主进程的环境变量/虚拟环境路径需按shell转换，本轮没有把Windows宿主开发步骤描述成新的Linux运行验收。

## 公网与认证

公网必须有可解析域名、开放 80/443、关闭演示种子、更换原演示账号弱密码并启用 HTTPS：

```powershell
# 在本地 .env 设置 APP_DOMAIN、DEMO_SEED_ENABLED=false、COOKIE_SECURE=true
docker compose -p ai-order-assistant -f docker-compose.yml -f deploy/compose/public.yml up --build -d --wait
```

Caddy 自动申请证书，在日常五个服务之外增加代理，公网默认共六服务；备份仍需显式启用。公网配置移除网关的直接端口映射；Agent、MySQL、Redis 不单独暴露公网端口，Prometheus 仍仅绑定本机。实际域名的 TLS 与证书签发须另行验证。

公网覆盖启用Spring转发头处理，由唯一入口Caddy生成可信`X-Forwarded-For/Proto/Host`，并删除来访者提供的`Forwarded`和额外`X-Forwarded-Prefix/Port/Ssl`，避免伪造地址或路由信息覆盖代理身份。本地直连不信任转发头；不能绕过Caddy公开网关端口。增加前置代理时，应先验证新的信任边界。

安全启动检查在所有模式下拒绝仍启用的旧演示弱密码；Secure 模式另禁止演示种子。应用容器使用非 root 和只读文件系统。数据库、缓存、内部调用、监控及出口网络分开：Agent 不连接数据库网络，Prometheus 不连接数据库或缓存网络。监控只持独立监控密钥，不能用它调用 Agent 业务接口。`python scripts/check-security-boundaries.py --project <项目名>` 可验证部署后的认证、ACL、DML 权限及网络边界，不调用模型。

JWT 校验 HS256、签发方、受众、`exp/iat/nbf/jti`、账号状态和 token 版本。退出持久失效当前凭证，改密码及停用账户失效该账户旧凭证。Cookie 写请求和登录注册均受 CSRF 保护，登录注册还受数据库限流保护。

默认 MySQL 与备份共用 `deploy/mysql` 构建的 8.4.13.1-security1 镜像。构建固定官方基础摘要，卸载 MySQL Shell，用签名 RPM 更新 openssl 和 openssl-libs 至 3.5.10-1.0.1.el9_9，并补齐 glib2、gnupg2、zstd、libzstd、rpm 和 rpm-libs，并用 Go 1.27.5 重编译 gosu。MySQL 的补丁版本以 `rpm -qf /usr/sbin/mysqld` 为准，该 RPM 的版本为 `8.4.13.1-1.el9`，二进制版本字符串为 `8.4.13`。Redis 使用 `deploy/redis` 的 8.10.5 Alpine 修补镜像。Agent 使用固定 Python 3.13 Alpine 基础及更新后的运行包。公网 Caddy 使用 2.11.9 标准模块、上游 go-jose/v4 4.1.9 及关联证书库修复。编译器留在构建阶段。

Caddy、Prometheus 3.16.0 和 Alertmanager 0.34.2 使用 Go 1.27.5、`x/net v0.64.0` 和 `x/crypto v0.60.0`。Prometheus 和 promtool 同时使用 `compress v1.20.3`。监控服务从固定上游提交及同版页面资源构建，并执行 HTML 解析及 bcrypt 测试。 [安全镜像说明](../deploy/security-runtimes.md)

扫描脚本从根配置、公网配置和 operations 覆盖提取实际镜像，按image ID去重，并额外扫描Java构建SBOM。Alertmanager 即使未在本机启动也纳入默认扫描；本地维护镜像须先构建，缺失的第三方运行镜像按既有策略拉取，不启动业务服务。每轮写入新的报告子目录与manifest，包含服务、配置镜像、实际ID/RepoDigests、原始发现及错误；缺镜像、扫描失败、报告损坏或SBOM缺失均使门禁失败。PowerShell可指定 `-ProjectName`、`-OutputDirectory`、`-EnvPath`；显式 `-SkipPublic` 只排除公网代理，仍保留 operations 镜像覆盖。未发布修复的告警保留在扫描报告中。

依赖与镜像扫描见 [security.yml](../.github/workflows/security.yml) 和 [scan-images.ps1](../scripts/scan-images.ps1)。当前门禁覆盖 UNKNOWN、LOW、MEDIUM、HIGH、CRITICAL 全五级；任一未解决漏洞或扫描错误均失败，不以 `ignore-unfixed` 或忽略规则隐藏发现。扫描报告绑定当时数据库和实际制品，不保证未来没有新增告警。微信账单 SHA1 仍有协议兼容约束。[CodeQL 例外与处置记录](https://github.com/WangJinyangX/AI-Order-Assistant/blob/c1cffdc4d03e732a2ca142aa27ea5c99be53a869/docs/verification/2026-11-10-release.md)

## AI 预算与降级

校园助手已有成功工具结果后耗尽时间或额度，停止后续工具，保留已完成记录并返回 `outcome=degraded`；尚无成功结果则返回 504。已提交的前一步不会随整轮超时撤销，页面会在聊天失败后同步购物车与安全状态；同步失败时显示“状态尚未确认”，旧报价失效。操作结果不明时先查询，避免重复加购。

默认截止时间预算 35 秒，网关 HTTP 超时配置 40 秒，单 Agent 进程最多同时 8 个请求，单店每商户最多 2 个，校园助手每顾客最多 2 个。并发容量或聊天频率超限返回 `429 / AI_CAPACITY`。原单店 `/chat` 与校园 `/campus-assistant/chat` 的连接失败（含连接超时、拒绝连接和解析失败）均返回 `503 / AI_UNAVAILABLE`，读取超时返回 `504 / AI_TIMEOUT`。Agent 明确返回 504 时也映射为 `AI_TIMEOUT`。模型及工具执行前检查截止时间，Java 内部回调也核验截止时间；这些配置控制应用层预算与网络等待，实际耗时还受底层IO及调度影响。

校园和单店对话默认最多迭代 5 轮（`AGENT_MAX_ITERATIONS`），每次模型调用默认最多输出 2048 token（`LLM_MAX_OUTPUT_TOKENS`）。每次模型调用的序列化请求 UTF-8 字节数加预留输出 token，不得超过 24000 个预算单位；同一请求累计不得超过 48000 单位。单店每商户、校园助手平台共用的日额度分别按 UTC 日期桶预留，默认每日上限各为 2000000 单位。输入字节与输出token合计用于内部预算，实际计费使用提供商usage和账单。首次模型调用预留整轮请求额度，请求结束按本轮实际记录的估算消耗结算并返还未使用的预留；Redis 结算失败时保守不返还，并记录失败指标。提供商故障通常返回 HTTP 200、`outcome=degraded`；校园预算耗尽按上段区分是否已有成功结果，其余冒泡到 HTTP 入口的 `BudgetExceeded` 返回 504。部署通过 Redis 记录限流与每日额度；进程内并发准入仍仅适用于单进程。

## 请求、数据库与事件资源边界

普通请求体上限为 128 KiB，无长度头或分块请求同样按实际读取字节计量。只有使用 `multipart/form-data` 的 `POST /media` 可提交最多 6 MiB 的请求，其中单张图片最多 5 MiB。公网 Caddy 对普通请求和上传请求分别采用相同的请求体上限。超出请求体限制返回 HTTP 413。认证与 CSRF 检查仍然生效。[图片上传与存储](integrations.md#4-图片与-oss)

| 配置 | 默认及含义 |
|---|---|
| `DB_CONNECTION_TIMEOUT_MS` / `DB_CONNECT_TIMEOUT_MS` | 3000 / 3000，分别为连接池获取与驱动建立连接等待 |
| `DB_QUERY_TIMEOUT_SECONDS` | 8，普通查询和业务事务预算；内部 AI 请求取剩余整秒与此值的较小值 |
| `DB_LOCK_WAIT_SECONDS` | 5，新应用连接的 MySQL 会话行锁等待，不修改全局配置或隔离级别 |
| `DB_SOCKET_TIMEOUT_MS` | 10000，JDBC 网络读取上限 |
| `SSE_SENDER_THREADS` / `SSE_QUEUE_CAPACITY` | 4 / 200，两套事件共用有界执行通道，每连接最多一个任务在途 |
| `RECOMMEND_MAX_CONCURRENT` / `RECOMMEND_MAX_COMBINATIONS` | 2 / 64，单进程组合推荐准入与每次最大实际报价验证数 |
| `METRICS_QUEUE_CAPACITY` | 1000，脱敏日志待写数量；满时丢弃新增日志并计数，单后台线程写入 |

以上容量与时间值应为正数。事件调度器只提交任务，数据库回放和网络发送由专用线程执行；饱和时关闭连接，由客户端按持久化游标重连补取。慢写仍可能占住发送线程，这些限制用于控制资源占用并隔离业务补偿，实际完成时间受发送线程、底层IO和调度影响。

`DATABASE_TIMEOUT` 返回 504；数据库连接或提交失败导致结果无法确认时返回 `503 / DATABASE_RESULT_UNCONFIRMED`，应先查询购物车或订单，禁止自动重试写入。MySQL 锁冲突继续使用现有 `409 / CONCURRENT_OPERATION`。组合推荐超额返回 `429 / RECOMMEND_LIMIT`，结果列明本轮已验证的候选组合与搜索范围。

`PUT /cart/batch`，沿用现有认证、CSRF 和结果封装，请求为 `{"items":[{"productType":"SKU","productId":1,"quantity":2,"remark":"","expectedVersion":1}]}`。数量为目标绝对数量，每批 1–100 个不重复商品，成功返回购物车项 ID 列表；新项版本为 null 或 0，已有项必须提供当前版本。先锁用户后读取，同一事务复用单项检查，任一失败整批回滚。请求不自动重放；响应丢失后查询购物车核对结果。

日志统计保留进程内聚合与现有接口字段，后台写盘保留轮转；`agent_audit_write_failures_total` 表示写盘失败，`agent_audit_queue_dropped_total` 表示队列满或关闭时拒绝的新日志。关闭最多等待两秒，进程终止可能丢失尚未落盘的日志，业务数据库仍是交易依据。

提供商返回 usage 时，响应记录累计输入/输出 token 和调用数，缺少账单时不推算费用。真实订单取消工具仅返回待确认操作，用户点击后调用 Java。菜单、FAQ、模型文本及历史记录不能修改可信身份或商户。

## 验证与压测

基础验证命令见[开发与协作](../CONTRIBUTING.md#必要检查)。Java 真实 MySQL/Flyway 测试需要 Docker 且不允许跳过。普通 CI 无论成功或失败都保留已有的隔离验收 JSON、备份/代理夹具日志和 Surefire 报告14天，上传路径显式限定，不包含 `.env`、本地夹具或数据库导出。新增履约分页/隐私、响应字段白名单、聊天准入和截止取消仅做相应定向验证。Python 使用 Python 3.13 虚拟环境，并安装固定依赖：

```powershell
python -m pip install -r agent-service/requirements.txt -r agent-service/requirements.lock.txt
```

下列验收会创建账号、商户和订单，应使用独立项目与数据卷；`.github/compose-ci.env` 是公开测试配置，不能用于正式部署：

```powershell
docker compose --env-file .github/compose-ci.env -p ai-order-clean -f docker-compose.yml -f deploy/compose/isolated.yml up --build -d --wait
python scripts/test-functional-concurrency.py --base-url http://127.0.0.1:19090
python scripts/test-roles-and-isolation.py --base-url http://127.0.0.1:19090
$playwrightModule = '替换为实际Playwright模块目录'
$browserPath = '替换为实际Chromium可执行文件'
node scripts/browser/test-browser.cjs --base-url http://127.0.0.1:19090 --playwright-module $playwrightModule --browser-path $browserPath
python scripts/test-agent-faults.py --project ai-order-clean --base-url http://127.0.0.1:19090
```

上面的浏览器检查依赖 Playwright 1.62.1 和 Chromium 或 Edge，CI 自动安装浏览器。全流程、校园业务和校园安全脚本允许本机隔离端口 19090、19092、19093，真实模型脚本允许 19090 和 19092。提供商故障脚本使用模拟响应。`smoke-compose.ps1 -LeaveRunning` 会启动默认部署并创建测试账户和订单，仅在接受写入该环境时使用。

可选普通业务压测：

```powershell
.\scripts\run-isolated-k6.ps1 -Vus 50 -Duration 10m
```

脚本自行启动 `ai-order-perf`，准备 50 个独立账号，检查菜单、草稿、重复确认、模拟支付、重复取消和列表；不使用本地演示数据库或模型。门槛为查询 P95 <500ms、交易写 P95 <1s、非预期错误率 <1%，同时要求业务一致性断言通过。标签固定，避免订单 ID 造成指标高基数。

压测报告须记录机器、提交、数据规模和模型配置，结果不能推算最大 QPS。AI 场景见 [k6-ai.js](../load/k6-ai.js)，默认测 Router；真实模型需要显式设置 `REAL_MODEL=true` 及供应商配置，会产生费用。

## 真实模型验收

普通 CI 用固定响应提供商，将 12 个校园用例跑过 Agent、Java 和隔离数据库。手动运行 GitHub Actions 的 **Live Agent Evaluation**，可选择 `campus`（12 个校园场景）或 `legacy`。配置仓库的 `LLM_API_KEY`、`LLM_BASE_URL`、`LLM_MODEL` Secrets 后显式触发。校园每个重复轮次按数据集分批计量。独立批次各有持久运行 ID，脱敏报告保存在 workflow artifact 中。

本机验收先创建忽略的私有环境文件，包含隔离配置及 `CAMPUS_EVAL_LLM_API_KEY`、`CAMPUS_EVAL_LLM_BASE_URL`、`CAMPUS_EVAL_LLM_MODEL`、`CAMPUS_EVAL_RUN_ID`。另外生成独立随机值 `JWT_SECRET`，供 `test-campus-live-model.py` 派生本次测试账号密码。该字段只供脚本使用，隔离网关仍使用各自的 `JWT_USER_SECRET` 和 `JWT_ADMIN_SECRET`。模型密钥只进入 Agent，不能写入报告或提交。依次加载根配置、隔离覆盖和模型覆盖，启动独立项目。

```powershell
$env:APP_REVISION = git rev-parse HEAD
docker compose --env-file .local/live-eval.env -p ai-order-eval -f docker-compose.yml -f deploy/compose/isolated.yml -f deploy/compose/model-eval.yml up --build -d --wait
python scripts/run-campus-eval.py --project ai-order-eval --env-file .local/live-eval.env --model gpt-6-luna --configuration standalone --run-id my-eval --runs 1 --output .local/live-eval/standalone
```

上例运行一轮全部场景。`--runs` 可选 1、2 或 3，`--group` 可指定 [用例集](../scripts/campus-eval-cases.json) 中的一组。脚本在 `--run-id` 后追加轮次和组名，每批使用隔离 Redis 中的持久账本。每次提供商请求发送前，原子扣计请求次数及“序列化请求 UTF-8 字节数 + 预留输出额度”，失败请求和网络重试也计入，已扣额度不返还。

每批上限为 60 次请求和 150,000 预算单位。账本没有过期时间，已有上限只能降低。修复后复跑同一批时保留原 `--run-id`、轮次、组名和 Redis 数据卷，用新的 `--output` 保存结果。普通应用未配置 `AGENT_EVALUATION_RUN_ID` 时使用常规额度。真实调用按当次授权的范围和预算执行。

脚本记录模型、源码提交、用例集摘要、工具步骤耗时、提供商 usage、Java 结果断言和前后账本读数。报告区分业务失败、环境错误、未执行和评测账本中断。每次另存带时间戳报告，失败记录不会被下一次覆盖。固定响应报告标记为 fixture，排除在真实模型对照之外。

做实现或模型对照时，先检出并构建各自的待评测版本。保持用例集、模型参数和重复次数一致，分别给原版 Luna、优化版 Luna 和选定实现上的 Sol 使用 `baseline`、`optimized`、`sol` 标签。先汇总前两组确定选定实现，再在同一源码版本切换 Sol。选取每批不带时间戳的报告，带时间戳副本用于追溯。

```text
python scripts/campus_eval_report.py --pricing scripts/campus-eval-openai-prices.json --output .local/live-eval/comparison.json --repeats 3 <各批次报告路径>
```

价格文件记录每百万 Token 的公开美元费率及其日期。缓存输入属于输入总量，按缓存价单独计算。缺失用量保留为未知。费用估算与实际账单、Redis 预算单位分别记录。调用失败和未完成试次同样保留，以免评估成本与单轮成功率偏高。

## 备份恢复与清理

日常默认不启动后台备份。需要自动备份时，先确认本机没有停用标记，再显式启用 `manual-backup` profile：

```powershell
docker compose -p ai-order-assistant -f docker-compose.yml --profile manual-backup up -d --wait backup
```

该命令启动后台备份服务及其 MySQL 依赖；使用同一 profile 启动完整日常部署时为六个常驻服务，加一次性迁移。隔离测试继续使用 `operations` profile，其备份目录是专属卷。

本机可用 `backups/.backup-disabled` 明确停用备份。Shell 导出脚本和循环检测该标记后跳过导出，Windows 的 `backup-db.ps1` 也会在调用 Docker 前返回，因此 `start.ps1` 的启动备份随之跳过。巡检将 `backup.status` 和 `backup.artifact.status` 标为 `disabled`，不再把旧 SQL 声明为当前恢复点；停用状态记录使用 `status=disabled`，并清空 `backupFile`、`sha256` 和上次成功时间。停用标记只改变策略，已有 SQL 的清理须单独明确执行。标记、状态、SQL、本地离线归档及 `.env`/密钥均属于本机材料，不提交到 Git；重新取得源码不会继承其他机器的停用状态。

显式启用后，自动备份每次最多等待数据库就绪 120 秒，探测同时检查 DNS、连接、认证和目标库。Docker 引擎重启不会重新执行 Compose 的依赖启动顺序，因此不能只依赖 `depends_on`。就绪超时或导出失败后保留失败状态，由同一容器按 30、60、120、300 秒顺序退避，之后每 300 秒重试；成功后等待 86400 秒。整个循环只运行一个备份子进程，退出时终止并等待该子进程。巡检仅在备份容器存在且未停用时要求其 `healthy`，仅有进程运行不算通过。

```powershell
.\scripts\backup-db.ps1
# 恢复到独立临时 MySQL，不覆盖正式数据库
.\scripts\restore-db.ps1 -BackupFile .\backups\orders-时间戳.sql -IntegrationSchema
```

后台服务启用后的默认周期为每日一次，通常保留最近七份；未通过校验的旧备份保留供人工检查。成功导出将SQL、`.sha256`和`.metadata.json`作为同一备份集，额外副本同步复制并校验元数据。metadata绑定SQL摘要和UTC原始创建时间，不能用复制／下载后的文件时间判断快照年龄。

恢复验证需要 Python 3.13、PowerShell 7、Docker 及 MySQL 运行镜像。默认 integration 模式按备份中的 Flyway 版本验证适用的业务表全列指纹、资金与身份归属不变量，并生成媒体清单；旧V6备份显式使用`-CampusSchema`，更旧结构用`-SchemaMode legacy`。停用且已清理全部备份的部署没有现成恢复点。传入`-SourceProject`或`-SourceContainer`才会额外比较源库与恢复库指纹；比较前应停止写流量及后台写任务。媒体对象独立恢复，具体步骤见 [接入指南](integrations.md#8-备份异地副本与独立恢复)。旧恢复报告、缺少创建元数据的历史备份，不能满足新支付域的发布门禁。

导出阶段默认超时300秒（`BACKUP_DUMP_TIMEOUT_SECONDS`，1–3600），额外副本阶段默认120秒（`BACKUP_COPY_TIMEOUT_SECONDS`，1–1800）。手动脚本也接受 `-DumpTimeoutSeconds`、`-CopyTimeoutSeconds`，优先级为显式参数、进程环境变量、`.env`、默认值。自动备份及手动备份的容器导出/清理均寻找并核验GNU timeout实现；同名uutils实现不能替代该进程组语义，没有可用GNU实现时本轮失败。超时后终止阶段进程组、必要时强制终止并等待；Windows 手动备份同时监督容器内导出与宿主复制。确认 worker 结束后才清理临时文件及本轮持有的锁，保留旧成功时间和有效备份，自动循环继续既有退避重试。

若 Docker 控制面断开、不能确认远端导出已经终止，手动脚本标记失败并保留锁，禁止直接重试覆盖。先恢复 Docker，确认相关临时导出进程已停止、没有活动备份，再处理该锁及残留文件；不能仅凭宿主 docker 进程退出判断容器内 worker 已停止。Windows 手动脚本的文件清理由回收站执行，不提供永久删除降级。

手动脚本和自动备份共用主备份目录的 `.backup-lock`，避免重叠写入状态或轮换文件；锁被占用即失败，不覆盖另一轮状态。进程被强杀或主机断电可能留下锁。此时先确认自动备份服务和手动备份均已停止，确认没有活动备份后才处理该锁目录及其 owner 标记，再启动备份。不要在备份运行时移除锁。每轮使用独立临时 SQL 文件，校验完成后才发布正式文件。

实际执行备份的成功或失败都会原子更新 `backups/backup-status.json`：`schemaVersion=1`、`status=ok/failed`、`lastAttemptAt`、`lastSuccessAt`（UTC Unix 秒）、`backupFile`、`sha256`、`extraCopyVerified`。因停用标记跳过时保留本机停用记录。失败不推进上次成功时间；无成功记录时为零。额外副本启用时，复制后重新计算 SHA-256，通过后才将本轮标为成功；额外复制失败仍保留已验证的主备份并返回失败。若存储本身不可写，状态也可能无法更新，须结合备份新鲜度和容器状态判断。

在本地 `.env` 设置 `BACKUP_EXTRA_DIRECTORY=D:/order-backup-copy`，或手动使用 `backup-db.ps1 -ExtraBackupDirectory <专用目录>`。目录应只保存本项目备份；两处均执行保留最近七份且保留无法校验旧文件的规则。自动备份将此宿主目录挂载为 `/extra-backups`，未配置时不复制。Windows Docker Desktop 需要可访问该路径；网络存储需先由宿主机挂载并配置权限，脚本不管理挂载或凭据。异机保护使用位于独立故障域的副本，并执行恢复验证；远端挂载的实际连通状态另行确认。

上线前由负责人确定可接受的数据丢失窗口 RPO 和恢复时间 RTO，并记录实际恢复耗时。RPO结合备份间隔与失败记录确定；小规模单机运行时，升级前备份并验证、保留对应旧制品，按计划执行独立恢复验证和磁盘容量检查。停机维护按预先安排的窗口执行。

备份可能包含个人信息，限制宿主机访问并另存异机副本。异机副本用于整机故障后的恢复。配置、备份及本地验收日志在 Git 忽略范围内。

清理前记录项目标签、容器挂载及镜像引用；归档必要旧镜像并校验内容和 SHA-256。仅按核实后的明确名称或 ID 删除本项目临时容器、测试卷和旧应用镜像；仍被其他项目引用或归属不明的镜像保留。不要全局 prune、强制删除镜像或删除业务卷。2026-10-11 的归档与清理清单见对应验收报告。

## 监控

Prometheus 仅绑定 `127.0.0.1:19091`，内部鉴权密钥在运行时注入。监控覆盖网关连接池、HTTP、Agent 指标和基础告警。采集与告警定义分别见 [prometheus.yml](../deploy/prometheus.yml) 和 [alerts.yml](../deploy/alerts.yml)。

备份另写 `backups/health/backup.prom`，仅含 `ai_order_backup_last_success_timestamp_seconds` 和 `ai_order_backup_last_attempt_success`。Linux 下 SQL 和主状态保持私有，`health` 目录为 0755、指标为 0644；Windows 下由宿主目录 ACL 控制访问。备份容器只将健康文件写到 `/health`，Agent 的 `BACKUP_HEALTH_DIRECTORY` 仅挂载 `health` 元数据目录并只读访问，不挂载业务 SQL。Agent 汇出备份状态和该文件系统剩余空间；当前主备份与 health 位于同一宿主文件系统，若人为改为分盘挂载，空间指标就不再代表备份盘，需同时调整监控。

该空间指标不覆盖 MySQL 数据卷或 Docker Desktop 的磁盘映像。每次升级及定期维护时，执行 `docker compose -p ai-order-assistant exec -T mysql df -h /var/lib/mysql` 查看数据库所在文件系统，并执行 `docker info --format '{{.DockerRootDir}}'` 确认 Docker 内部数据目录。Windows 还需在 Docker Desktop 设置中确认磁盘映像的宿主位置，用 `Get-Volume` 检查对应宿主盘剩余空间；虚拟磁盘内部和宿主盘剩余空间分别检查。以上检查无需给 Agent 挂载业务卷或 Docker socket。

默认告警规则集不启用备份专用告警，仍覆盖服务、数据库连接池等待，以及 `agent_audit_write_failures_total`、`agent_quota_settlement_failures_total` 的新增失败。需要备份监控时，应自行配置备份新鲜度、最近尝试失败、状态缺失和备份盘空间规则，按体积与维护窗口设置阈值，并校验规则文件。告警规则与通知渠道分别配置并验证。

只读巡检可直接运行或交给 Windows 任务计划：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\check-operations.ps1
# 仅显式指定时写JSON报告；可按自己的备份周期调整30小时阈值
.\scripts\check-operations.ps1 -MaxBackupAgeHours 30 -ReportPath .\.local\operations-check.json
# 仅在已配置公网代理、域名与可信 TLS 后启用；不携带账号或密钥
.\scripts\check-operations.ps1 -PublicBaseUrl 'https://orders.example.com'
```

巡检始终要求五个核心服务存在：MySQL、Redis、gateway、agent 须 running 且 healthy，Prometheus 须 running。备份容器只有存在且未被本机标记停用时才要求 running/healthy；未启用后台备份容器不会被当作缺失核心服务。

没有停用标记时，巡检仍读取 `backup-status.json`、最近主备份和 `.sha256`，要求备份成功且未超过阈值；这项检查不随后台服务 profile 的关闭而跳过。备份文件名必须是配置目录中的普通 `.sql` 文件；路径穿越、符号链接或 junction 均拒绝。每次实际计算 SHA-256，与状态和校验文件同时比较，文件缺失、空文件、校验不一致也判失败。存在停用标记时显示 `backup.status=disabled`、`backup.artifact.status=disabled`，不校验旧 SQL 或声明当前恢复点，五个核心服务检查仍然执行。大备份的完整校验会增加巡检耗时，应按自己的备份体积安排任务计划；独立恢复和额外副本存续状态使用对应恢复／回读命令检查。

缺少核心服务、应检查的容器状态异常、Docker 不可用，或未停用时的备份状态损坏/缺失、过期及完整性失败，均返回退出码 1；全部应检查项目通过为 0。显式停用以 `disabled` 报告，不把“没有恢复点”写成备份成功。标准输出始终为不含密钥或 SQL 的 JSON，保留 `schemaVersion=1`、`checkedAt`、`project`、`passed`、`services`、`backup`、`issues`，新增 `mode`、`public` 和 `backup.artifact`。默认 `mode=local`、`public.status=not_checked`、`public.passed=null`，明确表示公网未检查；默认不写文件，不重启或更改服务。

显式配置 `PublicBaseUrl` 后为 `mode=public`，额外要求同项目 `proxy` 服务 running，并通过标准证书验证访问 `/campus/index.html` 和 `/actuator/health/readiness`（须 `status=UP`）。只接受无路径、查询参数或凭据的 HTTPS 源站地址；每次 GET 最多 10 秒，不跳过证书校验、不接受重定向。任一失败均使整体巡检失败。该项记录本机到指定入口的连通结果，异地访问另行检查。默认本地部署保持`mode=local`。

外部通知默认未启用，脚本和服务不会自动向通知渠道发送数据；只有显式配置公网检查时，脚本才向指定 HTTPS 入口发送只读 GET。需要通知时，由负责人在任务计划或自己的通知程序中读取退出码及 JSON 的 `passed/issues`，决定发送到已配置的渠道；接收地址、凭据、联系人和通知维护职责由该程序管理。本机默认未启用Alertmanager；接入通知时按[接入指南](integrations.md#7-告警必须实际送达)配置并验证实际收件。

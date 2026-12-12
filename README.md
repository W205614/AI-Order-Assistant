# AI 点餐助手

[![CI](https://github.com/W205614/AI-Order-Assistant/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/W205614/AI-Order-Assistant/actions/workflows/ci.yml)
[![Security](https://github.com/W205614/AI-Order-Assistant/actions/workflows/security.yml/badge.svg?branch=master)](https://github.com/W205614/AI-Order-Assistant/actions/workflows/security.yml)

一个支持本地演示及指定外部服务接入的校园多店点餐系统。顾客可以直接选菜，也可以让 AI 按口味和预算推荐、准备跨店购物车；核对报价后统一结算，再由各店独立备餐、配送或自提。

项目采用 **Java 业务后端 + Python Agent**：Java 核验权限、价格、库存和订单，AI 负责理解需求与调用工具。创建订单和支付由顾客在页面确认。默认使用模拟支付、退款和本地图片存储，外部服务按需配置。

[快速开始](#快速开始) · [体验第一笔订单](#体验第一笔订单) · [核心能力](#核心能力) · [上线准入](docs/production-readiness.md) · [更多文档](#更多文档)

## 跨店点餐实拍

下图来自 v0.2.6 公开镜像的隔离验收，展示顾客选店、跨店购物车、AI 助手入口和订单状态。校区及商户均为合成数据，付款使用模拟渠道。[跟做第一笔订单](#体验第一笔订单)

![顾客手机端的选店、跨店购物车、AI 助手入口和订单状态](docs/screenshots/v0.2.6-customer-mobile.png)

## 核心能力

| 场景 | 已实现能力 |
|---|---|
| 顾客点餐 | 匿名浏览、跨店搜菜与比价、弱网结算恢复、按店追踪、复购预检和售后预估 |
| 商户与配送 | 接单备餐、规格售罄和恢复、骑手任务分组、交接码核验、异常备注与人工改派 |
| 资金与通知 | 本地模拟或微信服务商合单、异步退款、查单与对账、站内通知及可选短信 |
| 账号与媒体 | 验证手机号、密码找回、菜品／店铺图片、按订单权限访问售后凭证 |
| AI协助 | 按口味和预算推荐，支持优先同店或更快履约；Java 核价，选定方案后可一键加购 |

## 当前版本与维护

> 使用 v0.2.10 源码标签时，请从 [v0.2.10 发行页](https://github.com/W205614/AI-Order-Assistant/releases/tag/v0.2.10) 获取本版安装说明和不可变镜像摘要。应用镜像在源码提交后生成，下方的已发布版本记录对应此前的稳定版。

当前部署发行版为 **[v0.2.8](https://github.com/W205614/AI-Order-Assistant/releases/tag/v0.2.8)**，面向个人学习与本地多角色使用。本次安全补丁更新 MySQL 8.4.13.1、Redis 8.10.5 和 Prometheus 3.16.0，并纳入 Caddy 和 Alertmanager 的依赖修复。数据库使用 Flyway V11。

本次部署沿用 v0.2.6 的 Gateway 和 Agent **Docker/OCI 镜像**，平台为 Linux amd64。两张应用镜像的标签对应 v0.2.6 源码提交，摘要和许可材料仍随应用发行页提供。 [应用镜像与许可](https://github.com/W205614/AI-Order-Assistant/releases/tag/v0.2.6) · [镜像获取与数据库升级](docs/distribution.md#版本与镜像身份)

两张正式镜像已在隔离空库中完成匿名拉取、启动和校园业务回归。验收使用固定模型响应与模拟支付。发布前的真实模型对照使用独立的源码候选容器，优化版 Luna 从 29/36 提升到 36/36，续聊加购场景的中位输入 Token 下降 21.4%。 [发布验收](docs/verification/2026-12-10-v0.2.6.md) · [真实模型对照](docs/verification/2026-12-10-campus-agent-evaluation.md)

不使用时停止容器，保留源码、`.env` 和业务数据卷。后续按具体故障、安全问题或明确需求维护；再次运行、修改代码或启用外部服务时，按[运维指南](docs/operations.md)检查配置并执行相关验证。正式服务接入步骤见[上线准入](docs/production-readiness.md)。

## 快速开始

### 1. 前置条件

- 安装 Git、Docker 和 Docker Compose。Windows 使用 PowerShell 和 Docker Desktop 的 Linux 容器模式。发布镜像为 `linux/amd64`。Linux x86-64 的首次启动命令见下文，macOS、arm64 和模拟运行未纳入本版验收范围。
- 启动 Docker，确保本机 `9090`（应用）和 `19091`（监控）端口未被占用。
- 首次构建需要联网下载镜像与依赖；使用 Docker 部署无需在本机安装 Java、Python 或 MySQL。

### 2. 获取源码并配置

以下命令用于全新部署。已有数据库请先阅读[已有数据的升级](docs/distribution.md#已有数据的升级)和[备份策略](docs/operations.md#备份恢复与清理)。

安装使用 `v0.2.8` 标签中的部署配置和下方固定的应用镜像摘要。 [v0.2.8 Release](https://github.com/W205614/AI-Order-Assistant/releases/tag/v0.2.8)

```powershell
git clone --branch v0.2.8 --depth 1 https://github.com/W205614/AI-Order-Assistant.git
cd AI-Order-Assistant
$env:APP_REVISION = git rev-parse HEAD
.\scripts\initialize-env.ps1
```

初始化脚本生成私有 `.env` 和随机演示密码。保留 `DEMO_SEED_ENABLED=true` 可加载演示菜单。模型密钥可留空，普通点餐和模拟支付仍可用。配置字段见 [.env.example](.env.example)，请保管生成的 `.env`。

### 3. 启动

两条路线均使用仓库中的 Compose 和部署文件，启动 Gateway、Agent、MySQL、Redis、Prometheus 五个常驻服务，并执行一次性数据库迁移。

**使用发布的应用镜像（Windows PowerShell）**

```powershell
$gateway = 'ghcr.io/w205614/ai-order-assistant-gateway@sha256:727cf48064cc2fde4da1cd6c5a7fcee8a9ddbc056e3dea658918b260692dd8f0'
$agent = 'ghcr.io/w205614/ai-order-assistant-agent@sha256:e90bfebe9e63d2d2c051fe89d7d04c1242ad4e5857259117be736209bea56f23'
docker pull --platform linux/amd64 $gateway
if ($LASTEXITCODE -ne 0) { throw 'Gateway pull failed' }
docker pull --platform linux/amd64 $agent
if ($LASTEXITCODE -ne 0) { throw 'Agent pull failed' }
docker tag $gateway ai-order-assistant-gateway:latest
if ($LASTEXITCODE -ne 0) { throw 'Gateway tag failed' }
docker tag $agent ai-order-assistant-agent:latest
if ($LASTEXITCODE -ne 0) { throw 'Agent tag failed' }
docker compose --env-file .env -p ai-order-assistant -f docker-compose.yml build mysql redis prometheus
if ($LASTEXITCODE -ne 0) { throw 'Infrastructure build failed' }
.\start.ps1
```

MySQL、Redis、Prometheus 由本项目的 Dockerfile 在本地构建。应用镜像的本地 `latest` 别名供 Compose 启动，公开版本身份使用上面的完整摘要。

**从源码构建全部服务**：完成克隆后，在仓库根目录运行：

```powershell
$env:APP_REVISION = git rev-parse HEAD
.\start.ps1 -Build
```

两条路线都无需宿主安装 Java、Python 或 MySQL。`start.ps1` 会补全配置、按本机策略备份、配置数据库账号并执行迁移；不加 `-Build` 时复用已有镜像，缺少镜像时仍可能自动构建。首次预构建镜像的完整步骤、自定义项目名及故障检查见[首次镜像启动](docs/distribution.md#首次镜像启动)。PowerShell 执行策略受限时，可用 `powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1`，源码构建再加 `-Build`。

<details>
<summary>Linux：从源码首次部署</summary>

```bash
git clone --branch v0.2.8 --depth 1 https://github.com/W205614/AI-Order-Assistant.git
cd AI-Order-Assistant
cp .env.example .env
# 先按下方说明编辑 .env，再启动
APP_REVISION="$(git rev-parse HEAD)" docker compose --env-file .env -p ai-order-assistant -f docker-compose.yml up --build -d --wait
```

启动前，将 `.env` 中的数据库、Redis、平台及演示账号密码和认证密钥全部替换为各自独立的随机值。账号密码至少 12 位，认证密钥至少 32 字符；完整名称见 [.env.example](.env.example)。保留 `DEMO_SEED_ENABLED=true` 以体验演示数据，模型密钥可留空。数据库结构由一次性 `migrate` 服务更新，成功退出后才启动网关；五个日常服务持续运行。

Linux 使用预构建应用镜像的对应步骤见[应用分发](docs/distribution.md#linux-首次部署)。以上流程用于全新数据库；已有数据升级请先阅读[升级门禁](docs/distribution.md#已有数据的升级)。本轮没有验证 macOS 或 arm64。

</details>

从源码构建时，镜像对应当前检出的提交。需要运行正式分发的应用镜像时，使用上方的固定摘要。

需要断点调试时，使用 JDK21/Maven 和 Python3.13，按[宿主源码开发](docs/operations.md#宿主源码开发)配置独立数据库、迁移与两个进程。已有数据的镜像升级继续通过 `scripts/release.py` 的备份、独立恢复及迁移门禁，不通过覆盖日常 `latest` 标签代替升级。

### 4. 访问并登录

Gateway 的[就绪检查](http://localhost:9090/actuator/health/readiness)返回 `UP` 后，打开校园点餐页面。Prometheus 默认在 `http://localhost:19091/`。

| 角色 | 访问地址 | 本地演示账号 |
|---|---|---|
| 顾客（推荐从这里开始） | [校园点餐](http://localhost:9090/campus/) | `demo`，密码见本地 `.env` 的 `DEMO_CUSTOMER_PASSWORD`；也可在页面注册 |
| 商家 | [商户后台](http://localhost:9090/admin/) | 用平台管理员账号开通商户后，使用为该商户设置的店主账号 |
| 店员 | [商户后台](http://localhost:9090/admin/) | 由店主创建；处理本店订单并切换规格售罄状态，定价、库存数量和配送规则由店主维护 |
| 平台管理员 | [平台后台](http://localhost:9090/platform/) | 查看本地 `.env` 中的 `PLATFORM_ADMIN_USERNAME` 和 `PLATFORM_ADMIN_PASSWORD` |
| 骑手 | [骑手任务](http://localhost:9090/rider/) | 由平台创建账号并授权服务校区 |
| 原单店顾客 | [单店助手](http://localhost:9090/chat/) | 与校园顾客共用账号 |

全新部署默认提供“默认校区”、一家演示店及菜单，可先完成单店点餐。**默认启动不会生成完整多角色场景**；想直接展示跨店、优惠和配送，使用下方独立演示命令。自行配置时，先在平台后台开通更多商户，再由商家配置商品和服务校区；跨校区服务需要明确开启。

开启演示种子的全新数据库可使用 `demo`。平台初始化可能先创建管理账号，此时默认演示店没有 `admin` 店主。`DEMO_OWNER_PASSWORD` 适用于已生成的演示店主，或升级时仍在使用旧公开弱密码的演示账号。Windows 启动脚本生成独立随机密码。`.env` 包含私密配置，请勿提交或分享。公网部署前请按 [安全部署说明](docs/operations.md#公网与认证) 关闭演示种子并启用 HTTPS。

## 体验第一笔订单

建议先使用**到店自提**走完流程，之后再体验配送和骑手功能：

1. 在 [校园点餐](http://localhost:9090/campus/) 用演示顾客登录，选择“默认校区”，将履约方式设为“到店自提”，选择演示店。若使用配送，先展开“管理 / 添加收货地址”，保存并选择当前校区的地址。
2. 从菜单加入商品；有过敏需求时，先勾选具体过敏原并点击“确认本店过敏约束”。跨店需逐店确认，未保存的选择会阻止继续加购和报价。
3. 在购物车勾选需要结算的店铺，点击“计算所选店铺报价”，核对商品、费用和优惠，再点击“确认本次报价并创建订单”。首次体验可以不使用优惠券或预约。
4. 在“我的订单”中点击“统一模拟支付”，需在创建订单后十分钟内完成。刷新页面后，可在同一笔订单中看到支付结果。

要继续体验接单和取餐核验，使用[完整多角色演示](#一次准备完整多角色演示可选)，或让平台管理员开通商户，由店主配置商品和校区，然后在这家店下单。用独立浏览器窗口登录[商户后台](http://localhost:9090/admin/)，在“校园订单与配送”中依次点击“确认接单”“开始制作”“备餐完成”。顾客在订单中查看本人取餐码，商家输入该码并点击“核验自提”。

## 项目结构

| 目录 | 去哪里找什么 |
|---|---|
| `java-gateway/` | 业务接口、交易规则、静态页面、数据库迁移和 Java 测试 |
| `agent-service/` | Python Agent 编排、工具、FAQ、单元测试和模型评测 |
| `deploy/` | Compose 场景覆盖、代理、监控和备份配置 |
| `scripts/` | 启动辅助、巡检与系统验证，按[脚本索引](scripts/README.md)选择 |
| `load/` | k6 压测场景 |
| `docs/` | 业务说明、运维、截图与验收记录 |
| `.github/` | CI、依赖与镜像扫描、分发验证和手动模型评测 |

Java 使用 Spring Boot 和 Spring Security，Python 使用 FastAPI，校园对话按工具调用循环编排，单店对话使用 LangGraph，数据存储使用 MySQL 和 Redis。前端为 Java 直接提供的原生 HTML、CSS 和 JavaScript。

```mermaid
flowchart LR
    Browser[顾客／商户／平台／骑手] --> Proxy[Caddy：公网HTTPS]
    Proxy --> Java[Java：页面、身份及业务规则]
    Java --> MySQL[(MySQL：业务与后台任务)]
    Java --> Redis[(Redis：缓存与额度)]
    Java --> Agent[Python Agent]
    Agent -->|受限业务工具| Java
    Agent --> Redis
    Agent --> Model[已配置的模型服务]
    Java --> Providers[微信／短信／OSS／高德]
```

本地模式直接访问Java；公网模式由Caddy提供入口。外部能力按配置启用，Agent不直接操作业务数据库。持久化后台任务和第三方网络调用的边界见 [项目结构](docs/project-structure.md)。

Caddy 与监控镜像使用固定来源和修补后的 Go 依赖构建，MySQL、Redis 也使用项目维护的运行镜像。构建、许可材料、完整严重级别扫描与保留数据的更新边界见[安全镜像说明](deploy/security-runtimes.md)。

从页面的“计算所选店铺报价”跟到 Java 结算事务，可沿着[项目结构与阅读顺序](docs/project-structure.md#java从页面到交易)逐步阅读。

## 可选体验

### 开启 AI 对话（可选）

**不配置模型也能完成菜单点餐、报价、下单和模拟支付。** 校园页的“按预算查找组合”同样不依赖模型；自然语言对话需要模型服务。

编辑项目根目录的 `.env`，填写兼容当前 Agent 的模型服务配置：

```dotenv
LLM_API_KEY=你的模型密钥
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-6-luna
```

默认使用 OpenAI GPT-6 Luna。Agent 使用 Chat Completions，并为该模型设置 `reasoning_effort=none` 和 `max_completion_tokens`，供普通对话和业务工具调用共用；FAQ 保持本地检索。模型的接口要求见 [OpenAI 官方文档](https://developers.openai.com/api/docs/models/gpt-6-luna)。其他兼容提供商仍可通过这三个配置项选择。

保存后，在 Windows 重新运行 `.\start.ps1`，在 Linux 重新运行对应的 Compose 启动命令。更新 Agent 代码后首次启动加上 `-Build`（Compose 使用 `--build`）。调用模型可能产生提供商费用。

在校园页输入预算与口味，核对助手推荐的组合，再明确选择要加购的商品。到购物车核对 Java 返回的报价后，可以在页面确认下单和模拟支付。需要复现模型效果、调用用量或成本时，使用[隔离评测入口](docs/operations.md#真实模型验收)。

### 一次准备完整多角色演示（可选）

```powershell
.\scripts\start-demo.ps1 -Build
```

打开 [独立校园演示](http://127.0.0.1:19092/campus/)。脚本启动独立的 `ai-order-demo` 项目及数据卷，新增两个校区、两家店、顾客、两位店主、店员、两位骑手、店铺券与平台券、配送规则和预约时段。日常 `9090` 环境保留，演示环境默认不调用付费模型。

角色账号和密码保存在本机 `.local/demo/manifest.json`，平台账号在 `.local/demo/.env`，均不会提交 Git。按顾客、店主/店员、平台、骑手分别使用独立浏览器配置或窗口；管理端账号在同一浏览器配置内共用会话，请勿靠普通新标签页隔离角色。

选择名称包含“演示东校区”的校区，从演示饭堂和饮品店加购，领取优惠、核对报价，再亲自确认订单和模拟支付。随后由商家备餐、骑手抢单及核验送达；上方第一笔订单流程也可用于该环境，将端口改为 `19092` 并使用生成的账号。

再次运行该命令会复用场景，保留人工修改，不预造订单或支付。初始优惠有效 30 天，预约在初始化 15 分钟后截止；重新运行不会替换已过期或手动修改的数据，可在后台自行新增。已有清单而私有配置丢失时脚本拒绝重置，请保管两份文件。

### 继续体验配送与角色协作

1. 店主在“所属校区与跨校区配送”选择目的校区，核对配送费、起送金额和预计分钟数，再勾选开放并保存。切换校区会回填已保存规则；未配置校区默认不开放，保存后保留当前面板和校区选择。
2. 平台在“平台骑手”创建账号并勾选服务校区；店主可在店员管理中创建店员，用独立窗口登录商户后台体验接单与备餐。
3. 顾客使用配送方式下单并模拟支付，店主或店员备餐完成后，骑手可在任务池抢单、确认取餐，并用顾客提供的送达码核验完成。错误码会显示原因，允许核对后重新输入。
4. 骑手遇到问题可填写原因并“报告异常”。平台点击开通商户区的“刷新”或“刷新校园业务”，在“配送任务与改派”核对店内订单、店铺、目的校区和异常说明，再指定接续骑手。取餐后的任务不能释放回任务池。

## 试运营与外部服务接入

已选定的接入方向为微信服务商合单支付（Native/H5/JSAPI）、阿里云短信和 OSS、高德地址与骑行路线，以及外部 MySQL/Redis。各店独立收款，本轮不抽佣；平台券作为参与商户承担折扣的联合活动。

从 [服务接入指南](docs/integrations.md) 开始，按 [配置模板](deploy/integrations.env.example) 准备身份、资质、域名、权限和云资源。指南包含逐项配置、回调、启用命令、失败处理，以及告警、异地备份和固定镜像发布／回滚步骤。`python scripts/check-integrations.py --env-file .env` 可进行不发短信、不扣款、不调用模型的预检查。

上述服务已实现适配、迁移、页面和运维入口。外部服务默认关闭。需要接入时，准备对应账号、权限、密钥和资源，按指南配置并运行 `scripts/verify-live-integrations.py` 等验收命令。

## 稳定性与日常维护

在项目根目录运行 `.\scripts\check-operations.ps1` 可检查服务和备份状态。巡检参数、备份停用标记、恢复步骤和公网检查见[部署与运维指南](docs/operations.md)。

## 页面预览

截图来自 v0.2.6 公开镜像的隔离浏览器验收，使用合成校区、商户和模拟支付。

- [平台运营页面](docs/screenshots/v0.2.6-platform.png)展示经营金额、优惠成本和校区管理。

## 常见问题

- **打不开页面或启动未完成？** 确认 Docker 已启动、端口未被占用，再在项目根目录查看服务状态和日志：

  ```powershell
  docker compose -p ai-order-assistant -f docker-compose.yml ps
  docker compose -p ai-order-assistant -f docker-compose.yml logs --tail 100 gateway agent
  ```

- **下载中断或无法创建网络？** 构建配套镜像需要访问依赖仓库。下载遇到 `unexpected EOF` 时，确认网络可用后重试刚才的构建。Docker 报 `all predefined address pools have been fully subnetted` 时，请检查 Docker Desktop 的地址池与已有网络，再为新项目配置不冲突的地址段。
- **没有店铺、商品或无法报价？** 全新部署先选“默认校区”。自建店铺需启用接单、处于营业时间、有可售库存，并开放目的校区服务；配送还需选择地址。报价提示店铺不可提交时，按页面原因调整后重新报价。
- **AI 没有响应或提示不可用？** 检查模型配置是否已应用，并查看 Agent 日志；可继续使用普通菜单、购物车和结算流程。
- **修改后如何重新启动？** 仅修改 `.env` 时运行 `.\start.ps1`；修改应用或部署源码并选择重新构建时，先运行 `$env:APP_REVISION = git rev-parse HEAD`，再运行 `.\start.ps1 -Build`，以实际构建提交标记镜像。纯文档更新无需重建或替换已发布镜像；已有数据升级继续遵循[运维指南](docs/operations.md)的备份、恢复与发布门禁。
- **如何停止并保留数据？** 在根目录运行 `docker compose -p ai-order-assistant -f docker-compose.yml stop`。数据库保存在 Docker 数据卷中。Windows 下次可运行 `.\start.ps1`，Linux 使用对应的 Compose 启动命令。

## 更多文档

- [项目结构与阅读顺序](docs/project-structure.md)：目录职责、前后端入口和一笔订单的调用链。
- [校园业务说明](docs/campus-commerce.md)：跨店结算、优惠退款、预约履约及 AI 工具的详细规则。
- [部署与运维指南](docs/operations.md)：完整配置、Linux 部署、升级、HTTPS、备份恢复与监控。默认监控入口为 [Prometheus](http://localhost:19091/)。
- [试运营服务接入指南](docs/integrations.md)：微信合单、短信找回、图片、地图、云数据、告警投递、异地备份及发布回滚。
- [上线准入](docs/production-readiness.md)：个人版本保存、服务接入和发布验收步骤。
- [开发与协作](CONTRIBUTING.md)：本地环境、修改边界、必要检查与提交材料。
- [应用分发](docs/distribution.md)：两张 GHCR 应用镜像、源码版本、首次启动、许可材料与按摘要升级。
- [安全说明](SECURITY.md)：安全问题报告、版本检查与部署配置。
- [v0.2.8 部署安全补丁](https://github.com/W205614/AI-Order-Assistant/releases/tag/v0.2.8) · [v0.2.6 应用镜像](https://github.com/W205614/AI-Order-Assistant/releases/tag/v0.2.6)
- [v0.2.6 发布验收](docs/verification/2026-12-10-v0.2.6.md) · [校园 Agent 评测](docs/verification/2026-12-10-campus-agent-evaluation.md)

默认启动仍面向本地演示。真实服务以接入配置和本轮验收记录为准；自动派单、平台抽佣及骑手资金结算不在当前范围。商家确认实际食材与后厨交叉接触信息后录入过敏原资料。

## 许可证

项目原创代码采用 [MIT License](LICENSE)，Copyright (c) 2026 W205614。MIT 不覆盖整张容器镜像的第三方组件；来源、原始通知、许可及对应源码范围见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。GHCR 应用镜像、CI 基础设施归档和历史 Java 制品分别核验实际内容；容器对应源码由固定 Release 资产提供，不能只保留 SBOM 或根许可证。获取方法和历史入口迁移见[应用分发](docs/distribution.md)。

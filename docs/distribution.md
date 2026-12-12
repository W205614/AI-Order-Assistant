# 应用分发

> 当前源码对应 v0.2.10。正式发布后的镜像摘要及安装、升级命令以 [v0.2.10 发行页](https://github.com/W205614/AI-Order-Assistant/releases/tag/v0.2.10) 中固定的分发文档为准。下方上一版本的摘要不能用于升级到 v0.2.10。

应用通过 Gateway、Agent 两张 Docker/OCI 镜像交付。Maven 用于 Java 源码构建和测试。 [v0.2.8 部署发行](https://github.com/W205614/AI-Order-Assistant/releases/tag/v0.2.8) · [v0.2.6 应用镜像与许可](https://github.com/W205614/AI-Order-Assistant/releases/tag/v0.2.6)

## 当前部署版本 v0.2.8

本版更新 MySQL、Redis、Prometheus、Caddy 和 Alertmanager 的配套部署。Gateway 和 Agent 沿用 v0.2.6 镜像，数据库使用 Flyway V11。已有数据库先准备备份并独立恢复，再按升级步骤切换。 [已有数据的升级](#已有数据的升级)

## 版本与镜像身份

平台为 **Linux amd64**。部署配置和配套 Dockerfile 使用 `v0.2.8` 标签。下列应用镜像由 `v0.2.6` 源码提交 `3009a2238d183946507df30d34d99634850888d2` 构建，GHCR 镜像标签为该完整提交 SHA。 [应用镜像来源](https://github.com/W205614/AI-Order-Assistant/releases/tag/v0.2.6)

### GHCR 应用镜像

首次安装和部署使用仓库 manifest 摘要。完整源码 SHA 同时用作镜像标签，可用于核对发布来源。

```powershell
$gateway = 'ghcr.io/w205614/ai-order-assistant-gateway@sha256:727cf48064cc2fde4da1cd6c5a7fcee8a9ddbc056e3dea658918b260692dd8f0'
$agent = 'ghcr.io/w205614/ai-order-assistant-agent@sha256:e90bfebe9e63d2d2c051fe89d7d04c1242ad4e5857259117be736209bea56f23'
docker pull --platform linux/amd64 $gateway
docker pull --platform linux/amd64 $agent

docker image inspect --format '{{json .RepoDigests}}' $gateway
docker image inspect --format '{{json .RepoDigests}}' $agent
```

公开 GHCR 包允许匿名获取；需要认证时按 [GitHub Container registry 说明](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry)登录，不能把凭据写入仓库、Compose或示例。

拉取不会启动服务或替换现有容器。完整运行仍需 MySQL、Redis、Prometheus、迁移配置和私有 `.env`；这三个配套服务使用项目修补后的 Dockerfile，本项目未发布它们的 GHCR 包。应用镜像不携带业务数据库、账号、媒体或模型密钥，也不代表真实支付、短信或云环境已经验收。

### 镜像身份与使用验收

候选采用经核验的最终文件系统及运行 `Config` 制作单层镜像，并加入 `/licenses` 原始通知及固定对应源码入口。发布验收核对了候选归档与官方仓库摘要，并使用匿名拉取的镜像完成隔离空库启动及校园浏览器回归。 [v0.2.6 Release](https://github.com/W205614/AI-Order-Assistant/releases/tag/v0.2.6) · [发布验收记录](verification/2026-12-10-v0.2.6.md)

Docker save可能重新序列化配置JSON，因此运行配置字段相同，不保证配置字节或整个归档SHA相同。image ID在不同存储实现中可能表示manifest或config digest；工具沿实际描述链、按身份类型分别核对，不假设二者相等。拉取和升级使用Release记录的完整仓库manifest摘要，源码SHA、config digest、diffID和归档SHA不能互相替代。

发布维护使用 [publish-containers.yml](../.github/workflows/publish-containers.yml) 和 [publish-container-images.py](../scripts/publish-container-images.py)：从审查过的固定候选取得相同制品，校验当前包装提交的 CI/安全结果及原应用 Tag，验证归档的每张镜像、单层文件系统、运行配置和完整摘要，再推送并按 registry 摘要回拉。它不会重新构建应用，也不会部署日常环境。公开可见性和匿名拉取另以 Packages 页面及最终获取回执确认。

## 首次镜像启动

此流程用于全新仓库目录与空业务卷。检出 `v0.2.8` 标签，在仓库根目录运行以下 PowerShell 命令。首次下载与构建需要联网，并需空出 9090 和 19091 端口。 [v0.2.8 Release](https://github.com/W205614/AI-Order-Assistant/releases/tag/v0.2.8)

```powershell
$project = 'ai-order-assistant'
$envPath = Join-Path $PWD '.env'
$env:APP_REVISION = git rev-parse HEAD
.\scripts\initialize-env.ps1 -EnvPath $envPath
$gatewayImage = 'ghcr.io/w205614/ai-order-assistant-gateway@sha256:727cf48064cc2fde4da1cd6c5a7fcee8a9ddbc056e3dea658918b260692dd8f0'
$agentImage = 'ghcr.io/w205614/ai-order-assistant-agent@sha256:e90bfebe9e63d2d2c051fe89d7d04c1242ad4e5857259117be736209bea56f23'
docker pull --platform linux/amd64 $gatewayImage
if ($LASTEXITCODE -ne 0) { throw 'Gateway pull failed' }
docker pull --platform linux/amd64 $agentImage
if ($LASTEXITCODE -ne 0) { throw 'Agent pull failed' }
docker tag $gatewayImage "${project}-gateway:latest"
if ($LASTEXITCODE -ne 0) { throw 'Gateway tag failed' }
docker tag $agentImage "${project}-agent:latest"
if ($LASTEXITCODE -ne 0) { throw 'Agent tag failed' }
docker compose --env-file $envPath -p $project -f docker-compose.yml build mysql redis prometheus
if ($LASTEXITCODE -ne 0) { throw 'Infrastructure build failed' }
$images = docker compose --env-file $envPath -p $project -f docker-compose.yml config --images
if ($LASTEXITCODE -ne 0) { throw 'Compose configuration failed' }
foreach ($image in ($images | Sort-Object -Unique)) {
    docker image inspect $image --format '{{.Id}}'
    if ($LASTEXITCODE -ne 0) { throw "Required image missing: $image" }
}
.\start.ps1 -ProjectName $project -EnvPath $envPath
```

这里把同一已拉取镜像赋予 Compose 需要的本地名称，migrate 与 Gateway 使用同一镜像。`latest` 只是启动别名，版本身份仍以Release记录的仓库摘要核对。不要给这条镜像路线加 `-Build`；缺少可构建镜像时，即使不加它也可能自动构建，因此先准备全部镜像。源码 Docker 路线直接运行 `$env:APP_REVISION = git rev-parse HEAD` 和 `.\start.ps1 -Build`。

初始化脚本为缺失配置生成独立随机值，保留已有键，已有空值不会被重新生成。自定义 EnvPath 须先创建父目录。模型密钥可留空，普通点餐及模拟支付不依赖模型；`.env` 与生成账号不能公开。

`-ProjectName` 同时决定资源名和镜像前缀，`-p` 优先于 `COMPOSE_PROJECT_NAME`。Agent 的隐式镜像名为 `<项目>-agent:latest`。当前配套镜像为 `<项目>-mysql-runtime:8.4.13.1-security1`、`<项目>-redis-runtime:8.10.5-security1`、`<项目>-prometheus:3.16.0-security1`。换项目名不会自动隔开端口、根 backups 和其他绑定路径。并行环境按运维指南的隔离配置处理。 [隔离配置](operations.md#启动与配置)

### Linux 首次部署

检出 `v0.2.8` 标签后，执行 `cp .env.example .env`，将全部密码和认证密钥换成各自独立的随机值，模型密钥可留空。Linux 路线需自行准备随机配置，已有数据库需先完成备份和恢复验证。全新空库可按以下步骤使用应用镜像。

```bash
export APP_REVISION="$(git rev-parse HEAD)"
gateway='ghcr.io/w205614/ai-order-assistant-gateway@sha256:727cf48064cc2fde4da1cd6c5a7fcee8a9ddbc056e3dea658918b260692dd8f0'
agent='ghcr.io/w205614/ai-order-assistant-agent@sha256:e90bfebe9e63d2d2c051fe89d7d04c1242ad4e5857259117be736209bea56f23'
docker pull --platform linux/amd64 "$gateway" &&
docker pull --platform linux/amd64 "$agent" &&
docker tag "$gateway" ai-order-assistant-gateway:latest &&
docker tag "$agent" ai-order-assistant-agent:latest &&
docker compose --env-file .env -p ai-order-assistant -f docker-compose.yml build mysql redis prometheus &&
docker compose --env-file .env -p ai-order-assistant -f docker-compose.yml up --no-build -d --wait
```

源码Docker路线使用 `APP_REVISION="$(git rev-parse HEAD)" docker compose --env-file .env -p ai-order-assistant -f docker-compose.yml up --build -d --wait`。空库由MySQL初始化业务/迁移账号，migrate成功后网关才启动。已有卷不能直接套用首次步骤。本轮不据此声称macOS或arm64验收通过。

### 检查与停止

使用相同项目和配置执行 `docker compose --env-file .env -p ai-order-assistant -f docker-compose.yml ps --all`；五个常驻服务应正常，migrate应成功退出。打开 `http://127.0.0.1:9090/campus/`，就绪接口为 `/actuator/health/readiness`，Prometheus为 `http://127.0.0.1:19091/`。真实登录及代表订单按[第一笔订单](../README.md#体验第一笔订单)验证，页面可打开不等于业务通过。

查看日志用 `docker compose --env-file .env -p ai-order-assistant -f docker-compose.yml logs --tail 100 gateway agent migrate`；停止并保留数据用相同前缀执行 `stop`，不要删卷。拉取失败先核对平台、完整标签/摘要和访问条件，不以其他版本裸镜像替代。

## 已有数据的升级

以下命令用于已有数据的本机默认 Compose 部署。进入原部署目录，继续使用原有 `.env`、项目名及数据卷。先停止业务和后台写入，保留旧 MySQL 运行并导出日常库。恢复时用 `-RestoreImage ai-order-assistant-mysql-runtime:8.4.13.1-security1` 指定下方构建的新镜像，用 `-SourceProject ai-order-assistant` 或 `-SourceContainer` 比较源库与恢复库的指纹。使用实际备份文件与对应报告替换下方占位路径。 [v0.2.8 Release](https://github.com/W205614/AI-Order-Assistant/releases/tag/v0.2.8) · [备份和独立恢复命令](operations.md#备份恢复与清理)

如果日常备份已停用，使用 `backup-db.ps1 -OutputDirectory <新建的私有目录>` 单独导出一次，保留日常停用标记和监控状态。备份与报告需保留到升级和复验完成。

先构建 MySQL、Redis 和 Prometheus，再用新版 MySQL 镜像独立恢复。恢复验证通过后，按完整仓库摘要部署 Gateway 和 Agent，发布脚本会使用已经构建的配套镜像。

```powershell
$gatewayImage = 'ghcr.io/w205614/ai-order-assistant-gateway@sha256:727cf48064cc2fde4da1cd6c5a7fcee8a9ddbc056e3dea658918b260692dd8f0'
$agentImage = 'ghcr.io/w205614/ai-order-assistant-agent@sha256:e90bfebe9e63d2d2c051fe89d7d04c1242ad4e5857259117be736209bea56f23'
git fetch origin tag v0.2.8
if ($LASTEXITCODE -ne 0) { throw 'Deployment tag fetch failed' }
git switch --detach v0.2.8
if ($LASTEXITCODE -ne 0) { throw 'Deployment tag checkout failed' }
$env:APP_REVISION = git rev-parse HEAD
docker compose --env-file .env -p ai-order-assistant -f docker-compose.yml build mysql redis prometheus
if ($LASTEXITCODE -ne 0) { throw 'Infrastructure build failed' }
# 此处按上文用新版 MySQL 镜像独立恢复并对照源库指纹。
python scripts/release.py prepare --project ai-order-assistant --env-file .env --gateway-image $gatewayImage --agent-image $agentImage
if ($LASTEXITCODE -ne 0) { throw 'Release preparation failed' }
python scripts/release.py deploy --project ai-order-assistant --env-file .env --gateway-image $gatewayImage --agent-image $agentImage --backup-file 实际备份.sql --restore-report 实际独立恢复报告.json
if ($LASTEXITCODE -ne 0) { throw 'Release deployment failed' }
```

存在媒体记录时还需匹配的 `--media-restore-report`。`prepare` 只准备和检查配置。`deploy` 校验备份时效与指纹，复用既有业务卷，执行一次迁移并启动服务。公网、云配置和回滚见[固定镜像发布与回滚](integrations.md#9-固定镜像发布与回滚)及[配套镜像维护](../deploy/security-runtimes.md)。

部署后核对全部服务、业务入口及 MySQL、Redis、Prometheus 的实际镜像 ID。MySQL 的 `io.ai-order.gosu.go-version` 应为 `1.27.5`，Prometheus 的 `com.ai-order.security.compress` 应为 `v1.20.3`。如继续用 `start.ps1` 日常启动，验收通过后将已验证的 `$gatewayImage` 和 `$agentImage` 分别以 `docker tag` 同步到 `ai-order-assistant-gateway:latest` 和 `ai-order-assistant-agent:latest`。原环境处于停止状态时，验收结束后恢复停止。 [检查与停止](#检查与停止)

## 历史 Maven 入口迁移

当前应用入口已迁移为GHCR及源码启动，Maven仅用于本地Java构建和测试。v0.1.2曾发布薄JAR、POM及自身源码JAR；这是历史发表事实，不是v0.1.3的获取方式。旧v0.1.2应用包已纳入授权清退，具体执行与删除回执见 [v0.1.3 Release](https://github.com/W205614/AI-Order-Assistant/releases/tag/v0.1.3)；本文不再提供旧包获取教程。

正常历史Tag/Release、原JavaZIP、第三方源码、原始通知和恢复材料继续保留。旧版验证报告保留原测试与发表记录，由Release说明交代当前入口；不改写历史为从未发布Maven，也不因应用包退役删除对应源码。

## 容器的许可与对应源码

v0.2.6 应用镜像内的 `/licenses` 索引记录实际组件、对应源码和原始许可。Agent 的新增 Alpine 材料和校验清单随发行版下载。配套监控与反代镜像的 Go 1.27.5 输入单独固定。 [Alpine 源码](https://github.com/W205614/AI-Order-Assistant/releases/download/v0.2.6/AI-Order-Assistant-0.2.6-alpine-source-materials.tar.gz) · [SHA-256 清单](https://github.com/W205614/AI-Order-Assistant/releases/download/v0.2.6/AI-Order-Assistant-0.2.6-SHA256SUMS.txt) · [运行时输入锁](../licenses/runtime-source-20261210.json)

安全 CI 中可以下载的 Caddy、Prometheus、Alertmanager 镜像归档也属于分发。历史 7 份工件按每一层检查，包含已被后续 `COPY` 或包升级覆盖、仍实际存在于归档中的程序和包；仅检查最终 rootfs、根 MIT 或扫描报告不够。

[container-distribution.lock.json](../licenses/container-distribution.lock.json)固定实际组件与材料。历史基础材料由以下四份互补的Release资产提供，v0.1.3追加基础设施增量，不能只下载其中一份来替代完整清单：

| 标识 | 对应源码与原始通知 |
|---|---|
| `go-base` | [Go 基础材料](https://github.com/W205614/AI-Order-Assistant/releases/download/v0.1.2/AI-Order-Assistant-0.1.2-go-base-source-materials.tar.gz)：411 个模块版本项、主要程序源码、重建入口及已有工具链源码 |
| `ui` | [Web UI 材料](https://github.com/W205614/AI-Order-Assistant/releases/download/v0.1.2/AI-Order-Assistant-0.1.2-ui-source-materials.tar.gz)：Prometheus/Alertmanager 实际嵌入页面的来源、依赖锁和原始许可通知 |
| `os` | [OS/runtime 材料](https://github.com/W205614/AI-Order-Assistant/releases/download/v0.1.2/AI-Order-Assistant-0.1.2-os-source-materials.tar.gz)：基础层、BusyBox/uClibc、25 组 Caddy 系统源版本、Gateway/Agent 系统及语言运行时源码、配方和完整法律文本 |
| `go-additional` | [Go 追加材料](https://github.com/W205614/AI-Order-Assistant/releases/download/v0.1.2/AI-Order-Assistant-0.1.2-go-additional-source-materials.tar.gz)：其余 8 个模块版本项和另一版工具链源码 |

这四份历史材料覆盖 419 个 Go 模块版本项及 Go `1.26.8`、`1.26.10`、`1.27.3` 三版标准库源码。v0.1.3 增量归档补充当时新增的 28 个 Go 模块版本项及 Java、OS/runtime 对应材料，源包 SHA-256 为 `a65624290909fbd83c56421f25334da99aa87347a08c6a97819bcb0e3e8243d0`。 [源材料](https://github.com/W205614/AI-Order-Assistant/releases/download/v0.1.3/AI-Order-Assistant-0.1.3-release-delta-source-materials.tar.gz) · [全文通知](https://github.com/W205614/AI-Order-Assistant/releases/download/v0.1.3/AI-Order-Assistant-0.1.3-release-delta-NOTICES.txt) · [摘要清单](https://github.com/W205614/AI-Order-Assistant/releases/download/v0.1.3/AI-Order-Assistant-0.1.3-release-delta-source-materials.manifest.json)

BusyBox材料保留精确上游镜像层映射、配置、补丁、Buildroot和uClibc。v0.1.3的Java实际140个运行依赖中138个与更早材料字节相同，Okio/Kotlin两项升级补充精确材料；Agent的Python依赖、原生扩展及语言运行时按实际镜像核对。不能用基础设施Go清单替代Java/Python分发材料，也不因旧Maven入口清退删除这些材料。

维护时运行 [verify-container-distribution.py](../scripts/verify-container-distribution.py)，从上述固定 URL 下载并校验资产 SHA-256、内部逐文件摘要、原始通知和实际分发层。安全扫描及这项门禁均通过后，CI 才上传镜像归档与 `NOTICES.txt`、`source-materials.json`、`verification.json`；门禁不会因某个下载地址可访问或扫描全绿就跳过组件与源码匹配。

源码与法律材料的生成入口为 [fetch-distribution-materials.py](../scripts/fetch-distribution-materials.py)、[build-distribution-bundle.py](../scripts/build-distribution-bundle.py)及[源码准备工作流](../.github/workflows/prepare-license-materials.yml)。OS 与追加 Go 的原始输入分别由[OS 锁](../licenses/container-os-sources.lock.json)和[追加 Go 锁](../licenses/go-additional-source-inputs.json)固定，正文通知按原始字节去重并保留所有来源路径；JRE 法律例外、Go PATENTS 和系统通用许可证也在收集范围内。

历史 `legacy` scope保留OS/追加Go候选重建语义；v0.1.3历史增量使用 `scope=release-delta`、[增量输入锁](../licenses/release-delta-source-inputs.json)及明确 `--version 0.1.3`。此工作流的手动 `publish=true` 才允许向既有Release追加，可用成功 `prepared_run_id` 推广同仓库、同工作流的原候选，不重建另一份、不自动创建Tag/Release。发布前核对适用锁，同名不同字节必须失败。v0.1.4应用增量使用本文下方列出的独立输入锁与公开资产；各版本对应源码、通知、锁和回执按其覆盖范围保留，不因CI工件到期删除Release资产。

## 发布维护

1. 对干净应用源码运行适用测试、安全和质量检查，固定源码Tag、制品摘要及对应源码/通知；全部适用严重级别未解决告警或扫描错误均阻止安全门禁。
2. 完成相应分支/标签CI及许可门禁后，推广同一已验候选至两个GHCR仓库的完整源码SHA标签，不重新构建应用、不覆盖已有公开版本。
3. 实际匿名拉取标签与摘要，核对OCI描述链、config、层字节与运行配置，完成适用平台的隔离运行及约定本机环境验收。
4. 更新并远端核验文档入口、版本与验证边界，保留正常历史版本、附件和对应源码；历史Maven入口迁移状态见上节。

文档提交可晚于镜像来源，不能为使SHA相同重打Tag或重复发布。原Maven应用发布脚本和工作流已从当前工程回收，Git历史保留其实现；它们不是当前下载或发布入口。

旧版本保留，不重打 Tag 或覆盖历史附件。权限或材料不齐时如实记录受阻项，不将列表查询失败推断为没有包或无法推送。

v0.1.4 应用另提供[固定应用增量源包](https://github.com/W205614/AI-Order-Assistant/releases/download/v0.1.4/AI-Order-Assistant-0.1.4-application-delta-source-materials.tar.gz)、[完整原始通知](https://github.com/W205614/AI-Order-Assistant/releases/download/v0.1.4/AI-Order-Assistant-0.1.4-application-delta-NOTICES.txt)及[逐成员摘要清单](https://github.com/W205614/AI-Order-Assistant/releases/download/v0.1.4/AI-Order-Assistant-0.1.4-application-delta-source-materials.manifest.json)。源包 SHA-256 为 `a69e40fe57ce64d76c8cda4a25917771549353404329e993940b3fbc2973fb23`，固定输入见 [application-0.1.4-source-inputs.json](../licenses/application-0.1.4-source-inputs.json)。它补充 Okio 3.18.2、六个升级的 Python 分发以及 pydantic-core 锁中六个新增 Rust crate 版本的精确源码、匹配 wheel 与原始法律文本；其余组件按镜像 `/licenses/inventories/` 继续对应上述历史材料。下载新增量包不能代替历史完整源码和通知，Go 1.27.4 基础设施补件也不能代替本应用增量。

本机日常升级也可向 `scripts/release.py` 传入已有候选的完整 `sha256:<64位镜像ID>`，它不会拉取或重新构建本地镜像；registry 镜像仍使用 `仓库@sha256:<摘要>`。两条路径都要求匹配的数据库备份及独立恢复证据，不接受可变标签，也不会跳过迁移和数据保留门禁。本机镜像与公开应用包的身份及实际来源另留验收记录，不将本地镜像当作已经公开发布的镜像包。

## v0.2.0 应用增量材料

v0.2.0 的实际组件清单和第三方许可位于两个应用镜像的 `/licenses`。本版增量包含更新的 Java/Python 依赖和 Alpine 源码与配方，来源见[固定输入锁](../licenses/application-0.2.0-source-inputs.json)。镜像所用历史组件的对应材料按镜像内清单获取。

- [应用增量源包](https://github.com/W205614/AI-Order-Assistant/releases/download/v0.2.0/AI-Order-Assistant-0.2.0-application-delta-source-materials.tar.gz)
- [完整原始通知](https://github.com/W205614/AI-Order-Assistant/releases/download/v0.2.0/AI-Order-Assistant-0.2.0-application-delta-NOTICES.txt)
- [逐成员摘要清单](https://github.com/W205614/AI-Order-Assistant/releases/download/v0.2.0/AI-Order-Assistant-0.2.0-application-delta-source-materials.manifest.json)

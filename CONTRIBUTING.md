# 开发与协作

先按 [README](README.md) 运行本地演示，再阅读 [项目结构](docs/project-structure.md)、[业务规则](docs/campus-commerce.md) 和 [服务接入指南](docs/integrations.md)。真实服务与生产资源验收独立于日常开发，不用生产订单做测试。

## 环境与配置

完整运行优先使用 Docker Compose。本机开发 Java 需要 JDK 21 和 Maven。Agent 使用 Python 3.13，同时安装 `requirements.txt` 和 `requirements.lock.txt` 中的依赖。页面由 Java 直接提供，Node 和 Playwright 用于静态检查和浏览器验收。版本与安装命令见 [CI 工作流](.github/workflows/ci.yml)。

私有配置放在已忽略的`.env`及`.local/`。提交脱敏模板，不提交凭据、Cookie、验证码、手机号地址、支付唤起参数、数据库导出或私有测试账号。新增配置同步更新模板和所属文档。

## 修改边界

- Java 负责身份、价格、库存、资金和业务状态；Agent 通过受限工具调用 Java。
- 既有 Flyway 迁移保持不变，新增结构使用新的增量版本；修改支付状态时同时核对单店、跨店、售后和运营入口。
- 保持商户、金额、优惠快照及重复操作的幂等约束。渠道未知、受理、退款成功和终端送达分别表示各自事实。
- 跟随现有命名、依赖锁、异常与格式约定；第三方代码保留许可及来源，不手工修改生成或 vendor 分发文件。

## 必要检查

按改动及直接调用范围执行最小充分检查；CI 中的完整命令为准。在项目根目录可运行：

```powershell
python scripts/check-format.py
node scripts/check-static-js.mjs
python scripts/check-compose.py
python scripts/check-cloud-compose.py
mvn -B -ntp test -f java-gateway/pom.xml
Push-Location agent-service
python -m unittest discover -s tests -v
Pop-Location
```

Java 集成测试需要 Docker 和真实 MySQL。Python 的 Redis 条件测试需独立 Redis。验证记录分别填写通过、失败、跳过和未执行。浏览器验证、负载与恢复会写入夹具，只对独立测试项目执行，具体参数见 [脚本索引](scripts/README.md)。真实模型和外部渠道验收可能收费，须显式选择目标资源。

手动管理MySQL容器的Spring测试，在类结束时先通过`TestContextManager`将本类上下文移出缓存并关闭，再停止数据库及对应HTTP夹具。直接`context.close()`会留下关闭的缓存条目并干扰框架回调；只停数据库会让后台任务继续访问旧库。已有测试中的`markApplicationContextDirty`遵循Spring的[上下文回收语义](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-dirtiescontext.html)。

## 提交材料

提交或 PR 说明应包含具体问题、行为变化、影响范围、迁移或配置变化、本地验证命令与结果，以及尚未完成的生产验收。推送后核对该提交的 CI 结果，并在 PR 或交付记录中补充链接。

原创贡献按项目 [MIT License](LICENSE) 提交；确认自己有权贡献相关内容，第三方代码保留来源、版权和许可证，见 [第三方说明](THIRD_PARTY_NOTICES.md)。敏感问题按[安全说明](SECURITY.md)处理。

## 标记版本

发布前核对 Java `pom.xml` 与 Agent `app/main.py` 的版本，完成本地检查和适用的分支、标签 CI、安全及许可检查。Gateway 和 Agent 通过两张 Docker/OCI 镜像交付。手动工作流将已验收的候选镜像按完整源码 SHA 打标签并推送，分别记录源码标签、分发提交和仓库摘要。普通推送只触发验证，真实模型评测需手动选择，生产部署另行授权。

Maven 用于 Java 源码构建和测试，v0.1.2 的历史应用包已清退。获取与升级见[应用分发](docs/distribution.md)，历史记录见 [Maven 入口迁移](docs/distribution.md#历史-maven-入口迁移)。

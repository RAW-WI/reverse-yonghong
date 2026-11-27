# vividime 永洪 BI 逆向与报表生成

这个仓库记录永洪 BI 页面配置的实测证据，并使用 `vdbi` 将 JSON spec 与 ADS 查询构建成可导入的报表 jar。新页面默认生成永洪 BI 11.0 资源部署包，由用户在工厂平台人工导入和验收。

| 任务 | 入口 |
| --- | --- |
| 查某个功能怎么配，例如级联筛选、双轴或多页签 | [按功能查知识库](kb/README.md) |
| 从原型和数据源制作页面 | [页面开发流程](docs/workflows/report-development.md) · [可复用样例](examples/README.md) |
| 拆解导出的页面或资源包 | [逆向取证流程](docs/workflows/reverse-engineering.md) |
| 找项目页面、证据样本、交付物 | [报表与样本入口](报告页面/README.md) · [目录与归档规则](docs/仓库目录与归档规则.md) |
| 配置 Mac 或 Windows、验证产物、维护生成器 | [项目文档](docs/README.md) · [CLI 手册](vdbi_tool/README.md) |
| 同步 Mac、工厂 Windows 和团队知识 | [知识库与团队共享方案](docs/知识库与团队共享.md) |

Agent 从 [AGENTS.md](AGENTS.md) 进入。Mac 和 Windows 克隆同一受控 Git 仓库后，即可离线阅读 Markdown、检索配置名和追溯提交。

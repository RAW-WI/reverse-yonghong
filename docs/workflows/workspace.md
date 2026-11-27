# 页面工作区

新页面放在 `报告页面/<业务页面>/`。11.0 资源部署工作区使用 `YONGHONG-BI/`，10.2 模板使用 `yonghong/`。已有工作区沿用实际路径，可用 `--dir-name` 指向其目录名。

```text
报告页面/<业务页面>/
├── 上游原型或资料链接
└── YONGHONG-BI/
    ├── README.md   目标、数据、组件、验证状态和接手说明
    ├── NOTES.md    按日期记录决策、变更和待办
    ├── spec.json   生成器输入
    ├── build.sh    构建与验证
    ├── data/       建表、取数 SQL 与可共享测试数据
    ├── out/        本页交付 jar
    └── img/        本页验证截图
```

## 初始化或接手

从仓库根目录执行，示例路径先按实际业务新建页面目录。

```bash
mkdir -p '报告页面/业务页面'
cd vdbi_tool
python3 -m vdbi.cli workspace11 '../报告页面/业务页面' --title '业务页面' --table '<ADS 表>'
python3 -m vdbi.cli workspace11 '../报告页面/业务页面' --status
```

10.2 页面把命令换成 `workspace`。Windows 环境可在 `vdbi_tool/` 用 `py -m vdbi.cli` 执行相同 CLI 命令，`build.sh` 在有 `python3` 的 Git Bash 或 WSL 中运行。没有可用 Bash 时，在 `vdbi_tool/` 依次手动运行 `py -m vdbi.cli build11 <spec> -o <jar>` 和 `py -m vdbi.cli verify <jar>`，把 jar 输出到该工作区的 `out/`，并在 NOTES 写明操作和结果。

`--from` 可复用样例 spec，相对路径以仓库根目录为基准。从 10.2 样例迁移到 11.0 时，重新选择连接并检查组件写法。按[开发流程](report-development.md)核对业务目录、SQL、输出列、筛选和验收用例。根目录下的 `examples/` 保持可复用；若继续维护旧样例对应的业务页面，将页面 spec 和业务变更归入该页的工作区。

## 按状态更新

| 时机 | 更新 |
| --- | --- |
| 开工 | README 补业务目标、上游原型、目标版本、数据粒度、组件与查询映射。NOTES 记录假设及待确认项 |
| 修改 spec | 运行 `build.sh`；NOTES 记录原因、构建与验证结果。README 更新受影响组件与数据字段 |
| 新发现 | 单页特有问题写 NOTES。横跨页面的证据写[知识库](../../kb/README.md)，注明适用版本与未验证行为 |
| 交付或交接 | README 列出结构、目标版本运行、数值对账、工厂验收状态与证据链接；按[交付清单](handoff.md)核对 jar、spec、SQL、截图及人工导入说明 |

`--status` 用来查看基本文件和 jar 时间。最终交付仍以本次构建使用的 spec、产物和实际验收记录为准。本地自测紧接本次构建导入；工厂验证由用户人工完成。

跨机协作时，把可共享的 spec、脚本和页面文档存到仓库内，README 引用上游原型或受控地址。`jdy-main/` 属于忽略的第三方资料目录，页面放在该目录内时不会随 Git 同步。具体文件分类和共享范围见[仓库目录规则](../仓库目录与归档规则.md)。

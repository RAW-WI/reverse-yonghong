---
name: vividime-report
description: 根据原型、数据、SQL 或 JSON spec 生成可导入的永洪 BI（vividime）报表 jar。用于新建、修改或克隆页面，以及配置表格、图表、筛选、参数、页签和数据集。
---

# 生成永洪 BI 报表

在仓库根目录定位 `AGENTS.md` 和 `kb/README.md`。从[功能索引](../../../kb/README.md)找到与需求匹配的版本、配置、样例和验证证据，按需打开专题。

1. 按[页面 agent 契约](../../../docs/workflows/agent-contract.md)梳理原型、指标口径、ADS DDL 和验收用例。先查[样例](../../../examples/README.md)与知识库，自主完成能确定的配置，集中提出影响业务结果的未知项。
2. 按[开发流程](../../../docs/workflows/report-development.md)选择 11.0 资源部署、旧 10.2 模板或原包克隆。新页面按[工作区规范](../../../docs/workflows/workspace.md)初始化并运行 `build.sh`。
3. 需要复原尚未掌握的控件、事件或依赖时，转到 [vividime-learn](../vividime-learn/SKILL.md) 追踪证据，再决定使用已有配方、克隆还是补生成器能力。
4. 交付前分别记录结构、目标版本运行、数值和工厂验收结果，参照[工厂交付清单](../../../docs/workflows/handoff.md)。工厂平台由用户人工导入，线上核对限经授权的只读操作。

# 拆解、验证与知识沉淀

以下命令从仓库根目录运行。用环境变量传入源 jar，运行前确认路径。工具输出可能包含 SQL、资产路径或连接信息，检查后再共享。

## 1. 安全地盘点单个样本

```bash
SAMPLE="$PWD/报告页面/工厂已有页面导出/资源导出/工艺节拍.jar"
TASK_DIR="$(mktemp -d)"
shasum -a 256 "$SAMPLE"
cp "$SAMPLE" "$TASK_DIR/样本.jar"
(
  cd vdbi_tool
  python3 -m vdbi.factory "$TASK_DIR" --out "$TASK_DIR/scan.json"
  python3 -m vdbi.cli verify "$TASK_DIR/样本.jar" > "$TASK_DIR/verify.json"
  python3 -m vdbi.cli inspect "$TASK_DIR/样本.jar" > "$TASK_DIR/inspect.txt"
)
```

- `factory` **递归读取目录中的全部 jar**，默认会覆盖 `kb/factory/_scan.json`。为单包准备独立目录并显式给 `--out`。校验 `scan.json` 的 `jars/pages/parsed/failed` 和失败原因，不能只看命令成功退出。
- `inspect` 对树有深度和数组显示数量限制，map 仅显示计数。它适合定位，字段存在性和数组完整性须以 `g5io` 原始 AST 为准。资源部署导出查询和连接可能携带敏感内容。
- `verify` 侧重结构和引用一致性，针对生成/克隆产物；对复杂原始包的外部依赖或未知资产必须查看具体问题。不要用 `ok=true` 推断已执行 SQL、已渲染或工厂兼容。
- 在当前仓库快照，工艺节拍资源包含 19 条 ZIP 记录、2 个 Dashboard，扫描得到 2 页、0 解析失败；仅主页面是用户选择的页面，另一页为依赖。该数字是样本记录，不代表所有导出包。

查看全部 ZIP 条目类型时，可使用：

```bash
python3 - "$SAMPLE" <<'PY'
import collections, sys, zipfile
with zipfile.ZipFile(sys.argv[1]) as archive:
    counts = collections.Counter(n.split('-', 1)[0] for n in archive.namelist())
    print(dict(counts))
PY
```

报告模板可能仅有 `16902` 的内嵌结果快照；资源部署包可能含 `16897` 查询、`16903` 连接、其他查询类型、关联页、主题和样式。确认实际条目，不从文件扩展名推断包形态。快照中缺少 SQL 时把 SQL 标记为未知。

## 2. 功能定位与对照

| 学习目标 | 定位线索 |
|---|---|
| 页面与布局 | dashboard 的版本、画布尺寸、`elems`、元素的 `model.pos/size/depth`、组/页签的子元素引用 |
| 图表和表格 | 对应元素的 `model.qinfos`、`src`、维度/度量、聚合、排序、配色、列及样式引用 |
| 筛选与参数 | 控件列、控件参数名、页面参数、查询参数、`filter/filterMap0`、按钮提交类型及作用目标 |
| 查询与数据 | `AssetRef` 类型、路径和 ID，对应 `Query-*` 资产的 SQL 或直连表、输出列、参数、连接、依赖 |
| 联动与跳转 | 控件 links/interactions、目标页 16640 引用和依赖，检查目标是否在包内，必要时查目标页与其查询 |
| 导入导出 | `metaInfo` 的 selected、deps、资源路径、资产闭包及导入入口。对照产品导出和克隆产物 |

用 `vdbi.g5io.G` 实际接口名为 `from vdbi import g5io as G`。已知字段用 `G.get`、`G.val`、`G.map_dict` 逐层遍历；对前后导出分别记录版本、页面、控件名称和字段路径，再做差异分析。对无法解析的类、未知 tag 和外部资产保持原样记录，勿擅自赋予语义。

现有完整资源分析见 `报告页面/工厂已有页面导出/资源导出/分析/README.md`，其 `manifest.json`、`query-pages.json`、SQL 清单可用于定位和交叉验证；95 个报告模板样本见 `kb/factory/`。二者样本集合、时间、导出形式不同，统计不要混用。涉及完整资源包查询 SQL 时，复核与对应页面的绑定关系及参数来源。

## 3. 行为验证

- 保留两个仅改变目标配置的源文件，记录操作、版本、原始包哈希、字段变化；无法控制其他变化时只写推断。
- 验证筛选时指定初始状态、选择值、目标控件、查询执行证据及数据前后结果。验证多查询联动时逐个确认各查询及不应受影响的组件。导入、跳转、写回分别验证其实际目标与结果。
- 结构回环、Python verify、对应版本产品 Java 解析、本地导入渲染、交互 SQL/数值验证、工厂人工验收分别记录。10.2 产品类不能作为 11.0 原生结构的解析证明。
- 本地 BI 不可用时记录具体未验证的动作与可复现条件。禁止以参数名称或控件外观推定它已经生效。

## 4. 知识库修改卡

新增或更新 `kb/factory/01-elements.md`、`02-charts.md`、`03-filters-params.md`、`04-layout.md`、`05-queries.md` 或 `06-recipes.md` 的相关位置，并视情况更新 `00-index.md` 与生成器参考文档。按以下内容记录，复用已有章节，避免复制整份源包：

```text
能力与问题：
适用产品版本、包形态：
来源：导出来源路径、SHA-256、页面与元素名称、资产条目及字段路径
观察：原值、对照值、出现次数和样本总数
解释：结构事实 / 推断；可能的其他解释
验证：步骤、数据、实际结果、服务版本与时间
复用：现有生成入口、spec 写法或缺失的能力；跨环境连接与导入影响
限制：缺失资产、未知字段、未测动作、下一步最小验证
```

样本含连接或凭证时，不把口令、令牌、连接敏感字段、数据快照原文写入知识库或日志。涉及已有资产和连接的部署包交付时，说明它们的名称、依赖和可能产生的目标环境变更，由用户按工厂规则人工执行。

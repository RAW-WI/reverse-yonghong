# examples 索引（挑样例从这里开始）

每个 `*.json` 都是一页报表的完整 spec，配套 `out/*.jar` 保留了历史验证产物。新交付按当前 spec 在页面工作区重新构建。
状态含义：✅ 已端到端验证（页面出数 + 关键交互进 SQL）；⚠️ 实验/有已知缺陷；📦 仅产物（无 spec 或仅供导入验证）。

> 新页面从[开发流程](../docs/workflows/report-development.md)选择同版本样例，将 spec 复制到页面工作区，再改查询名、SQL、输出列和组件。11.0 工作区 `build.sh` 使用 `build11`。
> 之后分两种落法：**本地自测**才 `import` + 截图；**交付长安工厂**是把 jar 交给用户**手动导入**并绑定数据源（见 [handoff 清单](../docs/workflows/handoff.md)）。

## 一、明细表 + 筛选条（点筛选 → SQL 出现 WHERE）

| spec | 说明 | jar | 截图 | 状态 |
|---|---|---|---|---|
| [型砂分析-筛选.json](型砂分析-筛选.json) | 43 列型砂明细表 + 顶部筛选条（产线/检测类型/日期）+「查 询」按钮；`filter_bar: true` | [型砂分析-筛选.jar](out/型砂分析-筛选.jar) | [过滤后](out/型砂分析-筛选-过滤.png) | ✅ 过滤后 SQL 出现 `WHERE 生产线='铸造一线'` |
| [电压趋势5min-筛选版.json](电压趋势5min-筛选版.json) | 5min 折线 + 产线筛选条 + 日期筛选 + 提交；默认今天 | [电压趋势5min-筛选.jar](out/电压趋势5min-筛选.jar) | [docs/img/电压趋势5min-产线筛选.png](../docs/img/电压趋势5min-产线筛选.png) | ✅ 产线筛选通；⚠️ 日历筛选受产品缺陷限制（见手册 §10.8） |

要点：`filter_bar: true` 时生成器自动写 `hasFilterArea=false / filterArea=1 / commitType=-1`；过滤器 `col` 必须写**查询输出列名**；筛选页首屏可能空（产品行为），点一次「查 询」出数。

## 二、参数化查询（`?{NAME}` 可选块）

| spec | 说明 | jar | 截图 | 状态 |
|---|---|---|---|---|
| [型砂分析.json](型砂分析.json) | 43 列明细表 + 4 个查询参数（STIME/ETIME/LINE/TYPE），打开弹「参数」对话框，填完按参数过滤 | [型砂分析.jar](out/型砂分析.jar) | [参数过滤](out/型砂分析-参数过滤.png) | ✅ 参数块消失/生效与 SQL 均验证 |
| [型砂分析-参数版.json](型砂分析-参数版.json) | 用**参数控件**（列表参数 + 下拉参数）代替对话框 | [型砂分析-参数版.jar](out/型砂分析-参数版.jar) | [默认样式](out/型砂分析-筛选面板.png) | ⚠️ 旧 jar 的明细表绑定为 0 列，勿交付；当前生成器已修复列绑定。参数 pending 仍需在 BI 验证 |

要点：`params[].dtype` 用 **2**（字符串），别用 12；元素名不能与参数名同名；`?{NAME}` 的值由服务端自动加引号。

## 三、图表（折线 / 柱 / 组合 / 超限标红）

| spec | 说明 | jar | 截图 | 状态 |
|---|---|---|---|---|
| [电压趋势.json](电压趋势.json) | 12 个月 × 2 条母线折线，`y[].color` 分色；悬停值与库内一致 | [电压趋势.jar](out/电压趋势.jar) | [渲染](out/电压趋势-渲染.png) · [悬停](out/电压趋势-提示.png) | ✅ |
| [电压趋势5min.json](电压趋势5min.json) | **5 分钟粒度 + 默认今天 + 超限分色标红**（>235V 的区段变红，6 个度量） | [电压趋势5min.jar](out/电压趋势5min.jar) | [超限标红](out/电压趋势5min-超限红色.png) | ✅ 推荐作为「阈值标色」模板 |
| [铝水管理偏差分析.json](铝水管理偏差分析.json) | 柱状 + 折线 + 滚动表格的混合看板（live 取数） | [铝水管理偏差分析.jar](out/铝水管理偏差分析.jar) | [渲染](out/铝水管理偏差分析-渲染.png) | ✅ |
| [实时取数看板.json](实时取数看板.json) | 柱 + 饼 + 表的最小混合页 | — | — | ⚠️ 饼图在本机 10.2 渲染异常（列表+圆点），优先用折线/柱 |
| [发动机节拍看板.json](发动机节拍看板.json) | 早期学习样例：柱 + 饼 + 线 + 表 | [发动机节拍看板.jar](out/发动机节拍看板.jar) | — | ⚠️ 参考用（含过期样式/脚本） |

要点：每条 `y` 都要给 `color`；多系列用 SQL 透视成多列（`series` 传分组列名会崩）；x 轴分类 >12 且标签 >4 字符会被截断；图例不渲染（写进标题）。

## 四、页签 / 月份矩阵

| spec | 说明 | jar | 截图 | 状态 |
|---|---|---|---|---|
| [p111_capacity_match.json](p111_capacity_match.json) | 两个页签 + 柱线组合图 + SQL 透视的月份矩阵 | [P111产能匹配分析.jar](out/P111产能匹配分析.jar) | [渲染](out/P111产能匹配分析-渲染.png) | ✅ |

要点：页签用 `label` 和顶层元素名列表。月份列由 SQL 视图显式生成，原生交叉表尚待验证。配套脚本见 [P111 建表与视图](sql/p111_capacity.sql)。

## 五、只用来看产物 / 导入验证

| 产物 | 用途 |
|---|---|
| [out/节拍分析验证.jar](out/节拍分析验证.jar) | 桌面端「自动导入 → 落盘」链路验证用（无对应 spec） |
| [out/实时节拍分析.jar](out/实时节拍分析.jar) | 早期实时取数实验产物 |

## 六、数据准备脚本

| 文件 | 内容 |
|---|---|
| [电压趋势-建表.sql](电压趋势-建表.sql) | `ads_qos_voltage_trend`：2 母线 × 12 月 |
| [电压趋势5min-建表.sql](电压趋势5min-建表.sql) | `ads_qos_voltage_5min`：3 产线 × 288 槽 × 今天+昨天 |

两脚本都已在本地 MySQL 跑过；重新灌数：

```bash
docker exec -i local-mysql84 mysql -uroot -p123456 --default-character-set=utf8mb4 vividime < examples/电压趋势5min-建表.sql
```

## 七、按需求挑样例

| 我要做… | 直接抄 |
|---|---|
| 一张能滚动的明细表 | [型砂分析-筛选.json](型砂分析-筛选.json)（去掉 barfilter 即可） |
| 明细表 + 点筛选过滤 | [型砂分析-筛选.json](型砂分析-筛选.json) |
| 打开时弹框让用户输参数 | [型砂分析.json](型砂分析.json) |
| 页面上放参数控件（下拉/列表/日期） | [型砂分析-参数版.json](型砂分析-参数版.json) + [spec 参数节](../kb/guides/spec.md#参数控件params-非空时用) |
| 多系列折线 | [电压趋势.json](电压趋势.json) |
| 超过阈值的那段标红 | [电压趋势5min.json](电压趋势5min.json) |
| 默认只看今天 | 任意样例 + SQL 里 `where date(col)=curdate()` |
| 多页签 / 月份矩阵 | [p111_capacity_match.json](p111_capacity_match.json) |
| 从零写一页 | `python3 .claude/skills/vividime-report/scripts/scaffold_spec.py --help` |

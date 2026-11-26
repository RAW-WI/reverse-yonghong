# vividime 页面知识库

从本机安装自带的 **94 个页面 + 209 个组件**里统计出来的字段/取值语料，用来回答
「这个字段叫什么、该填什么类型、常见取值有哪些」，不用每次翻示例文件。

## 怎么来的 / 怎么更新

```bash
cd vdbi_tool
python3 -m vdbi.cli learn   # 一条命令：字段语料 + 页面目录 + 全部文档（约 15s）
# 等价于：
python3 -m vdbi.kb          # 扫 bihome/dashboard → ../kb/fields.json
python3 -m vdbi.kbdoc       # fields.json → 01..07 文档
python3 -m vdbi.catalog     # 全部页面 → ../kb/pages.json + 08-页面目录.md
```

`fields.json` 结构：`classes`（每个类的 index 与出现次数）、`elements`（元素类统计）、
`charts`（每种 mtype 的模板、槽位类、mopt 类、blend 取值）、`page`（页面顶层字段）、
`fields`（逐类字段：类型、出现次数、样例值）。

## 文档索引

| 文件 | 内容 | 什么时候看 |
| --- | --- | --- |
| [01-页面骨架.md](01-页面骨架.md) | 页面顶层字段、PageSetting、主题、页面尺寸 | 新建页面、调版面 |
| [02-元素类型.md](02-元素类型.md) | 各类元素的 index 与出现次数 | 想用某类元素但不知道类名 |
| [03-图表.md](03-图表.md) | 图表类型（mtype）、xcols/ycols 槽位、mopt、颜色、图例 | 做柱/线/饼/组合图 |
| [04-表格与交叉表.md](04-表格与交叉表.md) | TableElem / PivotElem 的列绑定与常用开关 | 做明细表、交叉表 |
| [05-容器与分页签.md](05-容器与分页签.md) | GroupContainer / TabElem 的 subs、alias、dir、几何 | 做多页签页面 |
| [06-过滤与参数.md](06-过滤与参数.md) | 过滤器与参数元素 | 做交互筛选 |
| [07-字段参考.md](07-字段参考.md) | 逐类字段全表（类型/次数/样例） | 查某个字段的确切写法 |
| [08-页面目录.md](08-页面目录.md) | 206 个自带页面按 68 个文件夹分类，标注尺寸/主题/元素/图表 | 找同类范例抄 |
| [09-套路库.md](09-套路库.md) | 大屏 / 门户 / 移动端 / 多页签报表 / 功能演示 的配方与 spec 片段 | 开工前定方案 |
| [10-文本参数控件类型.md](10-文本参数控件类型.md) | `TextParamModel` 的字符串/时间戳/时间/日期四种控件（11.0.6b 样本 + 工厂页面证据） | 做日期选择、参数控件时 |
| [11-11.0紧凑详情页样板.md](11-11.0紧凑详情页样板.md) | 用户优化的 TopN 详情页：紧凑顶栏、组件标题、分页表、级联筛选、单连接 | 做详情表 + TOP 图时 |

## 生成器里怎么用

- `vdbi/kbdoc.py` 里的 `MTYPES` / `MOPT` / `AGG` / `ELEMENT_INDEX` 就是这份语料的浓缩版，
  写 spec 时按它填 `chart` / `agg` 即可。
- 拿不准字段时：`python3 -m vdbi.cli inspect <某个自带页.db>` 直接看真实结构。
- 图表配色：`series[].color` 写 `#RRGGBB`，生成器会转成 `DefColorGuide(503).color` 的 ARGB。

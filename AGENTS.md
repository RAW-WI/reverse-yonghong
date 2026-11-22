# AGENTS.md — 给 codex / 其他编码 agent 的入口

本仓库是「vividime（永洪 BI）报表逆向 + 报表生成器」。你的主要工作通常是：**把数据变成一页可导入的报表 jar**。

## 先读这个技能

完整能力都在 [`.claude/skills/vividime-report/SKILL.md`](.claude/skills/vividime-report/SKILL.md)：

- [`references/spec.md`](.claude/skills/vividime-report/references/spec.md) —— spec 全字段
- [`references/recipes.md`](.claude/skills/vividime-report/references/recipes.md) —— 可直接复制的配方
- [`references/pitfalls.md`](.claude/skills/vividime-report/references/pitfalls.md) —— 28 条坑（先查这里再动手）
- [`references/verification.md`](.claude/skills/vividime-report/references/verification.md) —— 验证 / 日志 / 错误码 / 反编译

## 挑样例

现有 spec 的分类索引在 [`examples/README.md`](examples/README.md)（| 我要做… | 直接抄 |）。
新页面最快路径：复制一张同类 ✅ 样例 → 改 `data.name`/`data.sql`/`columns`/坐标 → build → import → 截图。

## 最小工作流

```bash
# 1) 建表 + 数据（中文必须 utf8mb4）
docker exec -i local-mysql84 mysql -uroot -p123456 --default-character-set=utf8mb4 vividime < examples/xxx-建表.sql

# 2) 写 spec（抄 examples/ 里同类页面改）
# 3) 生成 / 校验 / 导入
cd vdbi_tool
python3 -m vdbi.cli build ../examples/xxx.json -o ../examples/out/xxx.jar
python3 -m vdbi.cli verify ../examples/out/xxx.jar
python3 -m vdbi.cli import ../examples/out/xxx.jar --overwrite
```

打开 `http://127.0.0.1:8090/bi/Viewer?proc=1&action=viewer&db=__template__/<page_id>/<name>.db` 截图确认。

## 不允许违反的 6 条

1. 一次 `build` 必须紧跟一次 `import`（每次 build 的新 query uuid 要注册）。
2. 改 SQL 必须换 `data.name`（服务端不覆盖同名查询资产）。
3. SQL 显式列 + 中文别名，禁止 `select *`。
4. 过滤器 `col` 写**查询输出列名**。
5. `?{NAME}` 参数 `dtype` 用 2（字符串），不要 12。
6. MySQL 一律带 `--default-character-set=utf8mb4`。

## 深度背景（改生成器或排查机制时读）

- `docs/报表开发手册.md` —— 全流程手册（含 §9 图表、§10 5min/超限/日期参数的实测结论）
- `docs/筛选组件实现.md` —— 筛选链路源码级解读（351→401→319→WHERE）
- `docs/逆向报告.md` —— 二进制格式与类索引
- `vdbi_tool/README.md` —— CLI 与模块说明

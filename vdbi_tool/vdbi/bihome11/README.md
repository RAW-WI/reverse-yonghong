# 11.0 donor library（自动生成，勿手改）

`build11` 从这里读取 11.0 元素原型，代替 10.2 的 `bihome`：

- `dashboard/__component__/`：图表/文本/表格/空元素模板
- `dashboard/__typical_function_demonstration_file__/`：筛选控件、组合图 donor 页
- `templates/`：页面骨架、参数控件、筛选条控件

来源：`报告页面/工厂已有页面导出/资源导出/工艺管理中心.jar`（工厂 11.0.6b 资源导出）。
重新生成：

```bash
cd vdbi_tool
PYTHONPATH=. python3 scripts/make_bihome11.py
```

换工厂/版本后重新导出资源包，再跑一次上面的命令即可。

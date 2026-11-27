# 验证与排错

工厂交付先构建并做结构检查。若有可用环境，补同版本运行、筛选与数值对账，再由用户在目标工厂人工验收。11.0 对应命令见[页面开发流程](report-development.md)。

## 本地 10.2 模板验证

```bash
cd vdbi_tool

# 1) 结构自检（不需要 BI 服务）
python3 -m vdbi.cli build ../examples/<name>.json -o ../examples/out/<name>.jar
python3 -m vdbi.cli verify ../examples/out/<name>.jar        # 期望 ok:true, problems:[]

# 2) 导入并落盘
python3 -m vdbi.cli import ../examples/out/<name>.jar --overwrite   # 仅本地 BI；工厂平台由用户手动导入
# 落盘位置：/Applications/vividimeBI/vividime/bihome/dashboard/__template__/<page_id>/<name>.db

# 3) 打开页面（浏览器或 Playwright，headless 即可）
open "http://127.0.0.1:8090/bi/Viewer?proc=1&action=viewer&db=__template__/<page_id>/<name>.db"
```

Playwright 截图（一次性脚本，装过 playwright-core 可直接用）：

```js
const { chromium } = require('playwright-core');
const fs = require('fs');
(async () => {
  const br = await chromium.launch({ headless: true, executablePath: process.env.CHROME_BIN });
  const ctx = await br.newContext({ viewport: { width: 1600, height: 1000 } });
  if (fs.existsSync('/tmp/vv/cookies.json'))
    await ctx.addCookies(JSON.parse(fs.readFileSync('/tmp/vv/cookies.json', 'utf8')));
  const page = await ctx.newPage();
  await page.goto(process.argv[2], { waitUntil: 'networkidle' });
  await page.waitForTimeout(5000);
  await page.screenshot({ path: '/tmp/vv/page.png' });
  console.log('lines', await page.evaluate(() => document.body.innerText.split('\n').filter(t => t.trim()).length));
  await br.close();
})();
```

> 需要登录态时，先在浏览器登录一次，把 cookies 导到 `/tmp/vv/cookies.json`。
> DOM click 不触发提交，交互验证用真实坐标 `page.mouse.click(x, y)`。

## 看 SQL 有没有真的执行

```bash
# MySQL general log（容器内）
docker exec local-mysql84 sh -c "tail -n 300 /tmp/mysql-general.log" | grep -iE "select|where" | tail -5

# BI 服务日志
tail -n 200 /Applications/vividimeBI/vividime/log/bi.log | grep -E "execData|GQuery|DefGQuery|Exception"
```

判据：

| 现象 | 含义 |
|---|---|
| general log 出现 `SELECT … FROM (你的 SQL) SUB_QRY … WHERE …` | 查询 + 筛选都生效 |
| 只有你的 SQL、没有 WHERE | 筛选没进 SQL（看 pitfalls 11/12） |
| 完全没有 SQL，bi.log 有 `DefGQuery` | 元素退化成空网格（首屏 pending / 参数未提交 / 日期控件缺陷） |
| `执行数据失败` + 错误码 | 页面上会弹框；错误码 190000045 常见（列不存在/别名不匹配） |

## 常见错误码

| 码 | 含义 | 修法 |
|---|---|---|
| 110000038 | `资源 "…" 不存在` | 查询资产没注册（build 后没 import，或 `data.name` 写错） |
| 120000028 | `数据集没有定义连接` | 核对目标环境的连接与 `connection`/`connectionId`，必要时重新绑定 |
| 190000045 | 执行 SQL 失败 | 看弹框里的原因：列不存在 → 别名/列名不匹配 |
| 110099999 | `ClassCastException` | 页面骨架类型与元素不匹配（tab 页与普通页混用） |

## 二进制侧自检（改生成器时才需要）

```bash
# 逐字节往返一致性
python3 -m vdbi.cli rewrite ../examples/out/<name>.jar /tmp/repacked.jar

# 用产品自己的类库校验页面能被解析
bash scripts/java_check.sh ../examples/out/<name>.jar      # 期望 unread=0
```

## 反编译（要读服务端行为时）

```bash
JB=/Applications/vividimeBI/jdk/Contents/Home/bin/java
curl -sSL -o /tmp/cfr.jar https://repo1.maven.org/maven2/org/benf/cfr/0.152/cfr-0.152.jar
"$JB" -jar /tmp/cfr.jar g5.db.qry.EQuery            # 单个类
unzip -o product.jar 'g5/db/elem/FilterListElem.class' -d /tmp/px
"$JB" -jar /tmp/cfr.jar /tmp/px/g5/db/elem/FilterListElem.class
```

产品 jar：`/Applications/vividimeBI/vividime/product/product.jar`。
筛选链路的完整源码解读见仓库 `docs/筛选组件实现.md`。

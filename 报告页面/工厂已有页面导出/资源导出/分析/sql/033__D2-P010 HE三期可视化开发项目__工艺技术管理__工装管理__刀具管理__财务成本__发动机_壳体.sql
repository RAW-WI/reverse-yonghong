-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/刀具管理/财务成本/发动机_壳体
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: a72b5c22-ecdb-4b89-b774-c10a4f0a05ed
-- params: 
-- tables: ads_maf_xdl.QOS_DAOJU_INPOT

-- 刀具管理-财务成本（MySQL）
-- 输出字段：日期、对象类型、类型、成本（元/台）、月度单台工具成本（含刀具修理费）（元/台）、KPI指标、排序
-- KPI指标作为独立字段输出，月度和年度均按填报明细取平均值，不参与成本合计
-- 口径：当前年按月 + 最近两年按年（当前年和上一年）
-- 排序：末列 `排序` 为纯数字排序键，年份行取 YYYY00、月份行取 YYYYMM，
--   升序即“年份在前、月份在后，25 年在 26 年前”，供 BI 端直接使用（BI 常忽略 SQL 的 ORDER BY）。
-- 产量口径（2026-09-18 起）：费用与产量同源，均取 ads_maf_xdl.QOS_DAOJU_INPOT，
--   产量按 RECORD_TYPE 汇总 yield_value，不再经过产线代码 -> ERP名称映射。

WITH
-- 统计区间：以填报表 RECORD_TIME 的最大年份为当前年，向前覆盖上一年
ctx AS (
  SELECT
    COALESCE(m.max_year, YEAR(CURDATE())) AS cur_year,
    COALESCE(m.max_year, YEAR(CURDATE())) - 1 AS start_year,
    DATE_FORMAT(COALESCE(m.max_record_time, CURDATE()), '%Y-%m-01') AS month_end
  FROM (
    SELECT
      MAX(RECORD_TIME) AS max_record_time,
      MAX(YEAR(RECORD_TIME)) AS max_year
    FROM ads_maf_xdl.QOS_DAOJU_INPOT
    WHERE RECORD_TIME IS NOT NULL
  ) m
),
-- 填报明细：费用、产量、KPI 同表同键取出，RECORD_TYPE 即对象类型（发动机/壳体）
qos_base AS (
  SELECT
    RECORD_TIME AS record_date,
    RECORD_TYPE AS record_type,
    TOOL_COST AS tool_cost_amt,
    FIXTURE_COST AS fixture_cost_amt,
    REPAIR_COST AS repair_cost_amt,
    yield_value AS yield_qty,
    KPI AS kpi_amt
  FROM ads_maf_xdl.QOS_DAOJU_INPOT
),
qos_filtered AS (
  SELECT
    q.record_date,
    q.record_type,
    COALESCE(q.tool_cost_amt, 0) AS tool_cost_amt,
    COALESCE(q.fixture_cost_amt, 0) AS fixture_cost_amt,
    COALESCE(q.repair_cost_amt, 0) AS repair_cost_amt,
    COALESCE(q.yield_qty, 0) AS yield_qty,
    q.kpi_amt
  FROM qos_base q
  JOIN ctx c
    ON 1 = 1
  WHERE q.record_date IS NOT NULL
    AND q.record_type IS NOT NULL
    AND YEAR(q.record_date) BETWEEN c.start_year AND c.cur_year
),
-- 月度产量：同月同对象类型的多条填报明细统一汇总
prod_month AS (
  SELECT
    STR_TO_DATE(DATE_FORMAT(record_date, '%Y-%m-01'), '%Y-%m-%d') AS month_date,
    record_type,
    SUM(yield_qty) AS yield_sum
  FROM qos_filtered
  JOIN ctx c
    ON 1 = 1
  WHERE YEAR(record_date) = c.cur_year
  GROUP BY STR_TO_DATE(DATE_FORMAT(record_date, '%Y-%m-01'), '%Y-%m-%d'), record_type
),
-- 年度产量：按对象类型汇总当年/上一年产量
prod_year AS (
  SELECT
    YEAR(record_date) AS year_no,
    record_type,
    SUM(yield_qty) AS yield_sum
  FROM qos_filtered
  GROUP BY YEAR(record_date), record_type
),
-- 月度费用：三类成本求和，KPI 取平均
qos_cost_month AS (
  SELECT
    STR_TO_DATE(DATE_FORMAT(record_date, '%Y-%m-01'), '%Y-%m-%d') AS month_date,
    record_type,
    SUM(tool_cost_amt) AS tool_cost_sum,
    SUM(fixture_cost_amt) AS fixture_cost_sum,
    SUM(repair_cost_amt) AS repair_cost_sum,
    AVG(kpi_amt) AS kpi_avg
  FROM qos_filtered
  JOIN ctx c
    ON 1 = 1
  WHERE YEAR(record_date) = c.cur_year
  GROUP BY STR_TO_DATE(DATE_FORMAT(record_date, '%Y-%m-01'), '%Y-%m-%d'), record_type
),
-- 年度费用：按对象类型汇总，KPI 取平均
qos_cost_year AS (
  SELECT
    YEAR(record_date) AS year_no,
    record_type,
    SUM(tool_cost_amt) AS tool_cost_sum,
    SUM(fixture_cost_amt) AS fixture_cost_sum,
    SUM(repair_cost_amt) AS repair_cost_sum,
    AVG(kpi_amt) AS kpi_avg
  FROM qos_filtered
  GROUP BY YEAR(record_date), record_type
),
-- 月度单台成本：当月产量优先，当月无产量时回退当年产量
month_per_type AS (
  SELECT
    c.month_date,
    c.record_type,
    COALESCE(c.tool_cost_sum / NULLIF(COALESCE(pm.yield_sum, py.yield_sum), 0), 0) AS unit_tool_cost,
    COALESCE(c.fixture_cost_sum / NULLIF(COALESCE(pm.yield_sum, py.yield_sum), 0), 0) AS unit_fixture_cost,
    COALESCE(c.repair_cost_sum / NULLIF(COALESCE(pm.yield_sum, py.yield_sum), 0), 0) AS unit_repair_cost,
    c.kpi_avg
  FROM qos_cost_month c
  LEFT JOIN prod_month pm
    ON c.month_date = pm.month_date
   AND c.record_type = pm.record_type
  LEFT JOIN prod_year py
    ON YEAR(c.month_date) = py.year_no
   AND c.record_type = py.record_type
),
month_total AS (
  SELECT
    month_date,
    record_type,
    unit_tool_cost,
    unit_fixture_cost,
    unit_repair_cost,
    kpi_avg,
    (unit_tool_cost + unit_fixture_cost + unit_repair_cost) AS total_unit_cost
  FROM month_per_type
),
type_dim AS (
  SELECT '发动机' AS record_type
  UNION ALL
  SELECT '壳体' AS record_type
),
month_dim AS (
  SELECT 0 AS n UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL
  SELECT 4 UNION ALL SELECT 5 UNION ALL SELECT 6 UNION ALL SELECT 7 UNION ALL
  SELECT 8 UNION ALL SELECT 9 UNION ALL SELECT 10 UNION ALL SELECT 11
),
-- 当月日历：补齐当前年已发生月份，缺失月份的成本按 0 输出
month_calendar AS (
  SELECT
    STR_TO_DATE(
      DATE_FORMAT(
      DATE_ADD(
        STR_TO_DATE(CONCAT(c.cur_year, '-01-01'), '%Y-%m-%d'),
        INTERVAL d.n MONTH
      ),
      '%Y-%m-01'
      ),
      '%Y-%m-%d'
    ) AS month_date
  FROM ctx c
  JOIN month_dim d
    ON 1 = 1
  WHERE DATE_ADD(
          STR_TO_DATE(CONCAT(c.cur_year, '-01-01'), '%Y-%m-%d'),
          INTERVAL d.n MONTH
        ) <= STR_TO_DATE(c.month_end, '%Y-%m-%d')
),
month_total_full AS (
  SELECT
    DATE_FORMAT(c.month_date, '%Y-%m-%d') AS month_date,
    -- 排序键：月份行统一取 YYYYMM（用数值运算，Doris 不支持 CAST(... AS UNSIGNED)）
    (YEAR(c.month_date) * 100 + MONTH(c.month_date)) AS sort_key,
    d.record_type,
    COALESCE(t.unit_tool_cost, 0) AS unit_tool_cost,
    COALESCE(t.unit_fixture_cost, 0) AS unit_fixture_cost,
    COALESCE(t.unit_repair_cost, 0) AS unit_repair_cost,
    COALESCE(t.kpi_avg, 0) AS kpi_avg,
    COALESCE(t.total_unit_cost, 0) AS total_unit_cost
  FROM month_calendar c
  CROSS JOIN type_dim d
  LEFT JOIN month_total t
    ON c.month_date = t.month_date
   AND d.record_type = t.record_type
),
-- 年度单台成本：除以对应对象类型的年度产量
year_per_type AS (
  SELECT
    c.year_no,
    c.record_type,
    COALESCE(c.tool_cost_sum / NULLIF(p.yield_sum, 0), 0) AS unit_tool_cost,
    COALESCE(c.fixture_cost_sum / NULLIF(p.yield_sum, 0), 0) AS unit_fixture_cost,
    COALESCE(c.repair_cost_sum / NULLIF(p.yield_sum, 0), 0) AS unit_repair_cost,
    c.kpi_avg
  FROM qos_cost_year c
  LEFT JOIN prod_year p
    ON c.year_no = p.year_no
   AND c.record_type = p.record_type
),
year_total AS (
  SELECT
    year_no,
    record_type,
    unit_tool_cost,
    unit_fixture_cost,
    unit_repair_cost,
    kpi_avg,
    (unit_tool_cost + unit_fixture_cost + unit_repair_cost) AS total_unit_cost
  FROM year_per_type
),
year_calendar AS (
  SELECT c.start_year AS year_no FROM ctx c
  UNION ALL
  SELECT c.cur_year AS year_no FROM ctx c
),
year_total_full AS (
  SELECT
    yc.year_no,
    -- 排序键：年度行统一取 YYYY00，保证排在同年各月份行（YYYYMM，MM>=01）之前
    yc.year_no * 100 AS sort_key,
    d.record_type,
    COALESCE(yt.unit_tool_cost, 0) AS unit_tool_cost,
    COALESCE(yt.unit_fixture_cost, 0) AS unit_fixture_cost,
    COALESCE(yt.unit_repair_cost, 0) AS unit_repair_cost,
    COALESCE(yt.kpi_avg, 0) AS kpi_avg,
    COALESCE(yt.total_unit_cost, 0) AS total_unit_cost
  FROM year_calendar yc
  CROSS JOIN type_dim d
  LEFT JOIN year_total yt
    ON yc.year_no = yt.year_no
   AND d.record_type = yt.record_type
),
-- 年度行 + 月度行按 BI 输出结构展开：每种对象类型输出三类成本行
final_rows AS (
  SELECT
    y.sort_key,
    CONCAT(y.year_no, '年') AS stat_date,
    y.record_type AS biz_type,
    1 AS type_sort,
    '单台刀辅具成本' AS cost_type,
    y.unit_tool_cost AS cost_per_unit,
    y.total_unit_cost AS total_cost_per_unit,
    y.kpi_avg
  FROM year_total_full y

  UNION ALL

  SELECT
    y.sort_key,
    CONCAT(y.year_no, '年'),
    y.record_type,
    2,
    '工具工装成本',
    y.unit_fixture_cost,
    y.total_unit_cost,
    y.kpi_avg
  FROM year_total_full y

  UNION ALL

  SELECT
    y.sort_key,
    CONCAT(y.year_no, '年'),
    y.record_type,
    3,
    '单台刀具修理成本',
    y.unit_repair_cost,
    y.total_unit_cost,
    y.kpi_avg
  FROM year_total_full y

  UNION ALL

  SELECT
    m.sort_key,
    m.month_date,
    m.record_type,
    1,
    '单台刀辅具成本',
    m.unit_tool_cost,
    m.total_unit_cost,
    m.kpi_avg
  FROM month_total_full m

  UNION ALL

  SELECT
    m.sort_key,
    m.month_date,
    m.record_type,
    3,
    '单台刀具修理成本',
    m.unit_repair_cost,
    m.total_unit_cost,
    m.kpi_avg
  FROM month_total_full m

  UNION ALL

  SELECT
    m.sort_key,
    m.month_date,
    m.record_type,
    2,
    '工具工装成本',
    m.unit_fixture_cost,
    m.total_unit_cost,
    m.kpi_avg
  FROM month_total_full m
)
SELECT
  stat_date AS `日期`,
  biz_type AS `对象类型`,
  cost_type AS `类型`,
  ROUND(cost_per_unit, 1) AS `成本（元/台）`,
  ROUND(total_cost_per_unit, 1) AS `月度单台工具成本（含刀具修理费）（元/台）`,
  ROUND(kpi_avg, 1) AS `KPI指标`,
  sort_key AS `排序`
FROM final_rows
ORDER BY
  sort_key,
  CASE biz_type WHEN '发动机' THEN 1 WHEN '壳体' THEN 2 ELSE 9 END,
  type_sort;

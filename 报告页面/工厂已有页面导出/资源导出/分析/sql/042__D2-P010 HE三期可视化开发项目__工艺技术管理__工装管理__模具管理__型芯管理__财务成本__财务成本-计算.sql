-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/模具管理/型芯管理/财务成本/财务成本-计算
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: 8541a754-5438-482a-9e8d-f4dee5d9d7c6
-- params: 
-- tables: YONGHONG.QOS_MOLD_CORE_FINANCE_INPOT

-- 模具管理-型芯管理-财务成本（Oracle，永洪BI）
-- 展示口径：
-- 1) 年度：
--    - 上一年：全年平均值
--    - 当前年：取当前年最近一个有数据月份的月度值
-- 2) 月度：当前年每月平均值

WITH param_year AS (
  -- 当前年份
  SELECT EXTRACT(YEAR FROM SYSDATE) AS cur_year
  FROM dual
),

base_data AS (
  -- 原始数据：仅保留后续计算需要字段
  SELECT
    t.record_type,
    t.record_period,
    t.actual_unit_cost,
    t.target_unit_cost
  FROM YONGHONG.QOS_MOLD_CORE_FINANCE_INPOT t
  WHERE t.record_period IS NOT NULL
),

previous_year_data AS (
  -- 上一年度数据：按业务类型计算全年平均值
  SELECT
    b.record_type,
    EXTRACT(YEAR FROM b.record_period) AS stat_year,
    AVG(b.actual_unit_cost) AS actual_unit_cost,
    AVG(b.target_unit_cost) AS target_unit_cost
  FROM base_data b
  CROSS JOIN param_year p
  WHERE EXTRACT(YEAR FROM b.record_period) = p.cur_year - 1
  GROUP BY
    b.record_type,
    EXTRACT(YEAR FROM b.record_period)
),

month_data AS (
  -- 当前年度月度数据：按业务类型、月份聚合
  SELECT
    b.record_type,
    TRUNC(b.record_period, 'MM') AS stat_month,
    AVG(b.actual_unit_cost) AS actual_unit_cost,
    AVG(b.target_unit_cost) AS target_unit_cost
  FROM base_data b
  CROSS JOIN param_year p
  WHERE EXTRACT(YEAR FROM b.record_period) = p.cur_year
  GROUP BY
    b.record_type,
    TRUNC(b.record_period, 'MM')
),

current_year_latest_month AS (
  -- 当前年度数据：
  -- 每个业务类型分别取当前年最近一个有数据月份
  SELECT
    x.record_type,
    x.stat_month,
    x.actual_unit_cost,
    x.target_unit_cost
  FROM (
    SELECT
      m.record_type,
      m.stat_month,
      m.actual_unit_cost,
      m.target_unit_cost,
      ROW_NUMBER() OVER (
        PARTITION BY m.record_type
        ORDER BY m.stat_month DESC
      ) AS rn
    FROM month_data m
  ) x
  WHERE x.rn = 1
),

year_data AS (
  -- 合并上一年度全年平均值和当前年度最近月份值
  SELECT
    p.record_type,
    p.stat_year,
    p.actual_unit_cost,
    p.target_unit_cost
  FROM previous_year_data p

  UNION ALL

  SELECT
    c.record_type,
    py.cur_year AS stat_year,
    c.actual_unit_cost,
    c.target_unit_cost
  FROM current_year_latest_month c
  CROSS JOIN param_year py
),

union_data AS (
  -- 合并年度与月度数据
  SELECT
    1 AS period_sort,
    'YEAR' AS period_type,
    TO_CHAR(y.stat_year) AS period_label,
    y.record_type,
    y.actual_unit_cost,
    y.target_unit_cost,
    y.stat_year AS sort_year,
    0 AS sort_month
  FROM year_data y

  UNION ALL

  SELECT
    2 AS period_sort,
    'MONTH' AS period_type,
    TO_CHAR(m.stat_month, 'YYYY.MM') AS period_label,
    m.record_type,
    m.actual_unit_cost,
    m.target_unit_cost,
    EXTRACT(YEAR FROM m.stat_month) AS sort_year,
    EXTRACT(MONTH FROM m.stat_month) AS sort_month
  FROM month_data m
)

SELECT
  u.period_type AS period_type,             -- 时间粒度：YEAR/MONTH
  u.period_label AS period_label,           -- 展示时间：如 2025、2026.01
  u.record_type AS biz_type,                -- 对象类型：发动机/壳体
  ROUND(u.actual_unit_cost, 2) AS actual_unit_cost, -- 柱状图：实际单台成本
  ROUND(u.target_unit_cost, 2) AS target_unit_cost  -- 折线图：目标单台成本
FROM union_data u
ORDER BY
  u.record_type,
  u.period_sort,
  u.sort_year,
  u.sort_month;

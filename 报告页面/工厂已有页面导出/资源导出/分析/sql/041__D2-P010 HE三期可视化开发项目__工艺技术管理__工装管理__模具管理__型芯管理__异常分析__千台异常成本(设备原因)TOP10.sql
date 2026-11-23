-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/模具管理/型芯管理/异常分析/千台异常成本(设备原因)TOP10
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: fd49d09b-32b2-4ca7-95cb-7e46a85a583d
-- params: end_date, exception_reason, machine_model, mold_type, start_date, workshop_name
-- tables: ads_maf_xdl.ads_qos_jdy_mold_core_anomaly_analysis_d_full

-- 模具管理-型芯管理-异常分析-千台异常成本TOP10（MySQL）
-- 口径说明：
-- 1) 数据源固定分区 ds = '99991231'，避免全分区扫描。
-- 2) 过滤条件：异常原因、车间、模具类型、机型（多选）、日期范围（可选）。
-- 3) 机型多选参数传值示例：NE缸体,NE缸盖（英文逗号分隔）。
-- 4) 指标口径：按筛选条件聚合 cost_price，取异常成本 TOP10。

WITH base_data AS (
  SELECT
    a.data_year,
    a.data_month,
    a.data_day,
    a.workshop_name,
    a.mold_type,
    a.machine_model,
    a.mold_archives_no,
    a.exception_reason,
    CAST(a.cost_price AS DECIMAL(18, 4)) AS cost_price,
    STR_TO_DATE(
      CONCAT(a.data_year, LPAD(a.data_month, 2, '0'), LPAD(a.data_day, 2, '0')),
      '%Y%m%d'
    ) AS stat_date
  FROM ads_maf_xdl.ads_qos_jdy_mold_core_anomaly_analysis_d_full a
  WHERE a.ds = '99991231'
    AND a.cost_price IS NOT NULL
),
filtered_data AS (
  SELECT
    b.data_year,
    b.data_month,
    b.data_day,
    b.workshop_name,
    b.mold_type,
    b.machine_model,
    b.mold_archives_no,
    b.exception_reason,
    b.cost_price,
    b.stat_date
  FROM base_data b
  WHERE 1 = 1
    <exception_reason>
      AND (
        '全部' = ?{exception_reason}
        OR b.exception_reason = ?{exception_reason}
      )
    </exception_reason>
    <workshop_name>
      AND (
        '全部' = ?{workshop_name}
        OR b.workshop_name = ?{workshop_name}
      )
    </workshop_name>
    <mold_type>
      AND (
        '全部' = ?{mold_type}
        OR b.mold_type = ?{mold_type}
      )
    </mold_type>
    <machine_model>
      AND (
        '全部' = ?{machine_model}
        OR FIND_IN_SET(
          REPLACE(COALESCE(b.machine_model, ''), ' ', ''),
          REPLACE(REPLACE(?{machine_model}, '，', ','), ' ', '')
        ) > 0
      )
    </machine_model>
    <start_date>
      AND b.stat_date >= STR_TO_DATE(?{start_date}, '%Y-%m-%d')
    </start_date>
    <end_date>
      AND b.stat_date <= STR_TO_DATE(?{end_date}, '%Y-%m-%d')
    </end_date>
),
agg_data AS (
  SELECT
    f.exception_reason,
    f.workshop_name,
    f.mold_type,
    f.machine_model,
    f.mold_archives_no,
    CAST(SUM(f.cost_price) AS DECIMAL(18, 4)) AS total_cost_price,
    CAST(AVG(f.cost_price) AS DECIMAL(18, 4)) AS avg_cost_price
  FROM filtered_data f
  GROUP BY
    f.exception_reason,
    f.workshop_name,
    f.mold_type,
    f.machine_model,
    f.mold_archives_no
),
ranked_data AS (
  SELECT
    a.exception_reason,
    a.workshop_name,
    a.mold_type,
    a.machine_model,
    a.mold_archives_no,
    a.total_cost_price,
    a.avg_cost_price,
    ROW_NUMBER() OVER (
      ORDER BY a.total_cost_price DESC, a.mold_archives_no ASC
    ) AS rn
  FROM agg_data a
)
SELECT
  r.exception_reason AS `异常原因`,
  r.workshop_name AS `车间`,
  r.mold_type AS `模具类型`,
  r.machine_model AS `机型`,
  r.mold_archives_no AS `展示名称`,
  r.total_cost_price AS `千台异常成本`,
  r.avg_cost_price AS `平均异常成本`
FROM ranked_data r
WHERE r.rn <= 10
ORDER BY r.rn;

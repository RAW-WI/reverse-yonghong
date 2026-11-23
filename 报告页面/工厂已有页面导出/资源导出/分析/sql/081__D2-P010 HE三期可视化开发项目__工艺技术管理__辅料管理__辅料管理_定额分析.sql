-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/辅料管理/辅料管理_定额分析
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: 1346a437-b20f-4490-a6b4-fe19785366ee
-- params: 
-- tables: ads_maf_xdl.ads_qos_jdy_auxiliary_material_quota_analysis_d_full, ads_maf_xdl.qos_auxiliary_material_quota_analysis_remark

-- 永洪 BI 辅料定额分析车间超差率宽表，使用 ads_maf_xdl 的 Doris 数据源。
-- 序号、车间、YTD 指标、12 个月和备注沿用原宽表 31 列的名称与顺序。
-- 永洪取数据集元数据时会追加 LIMIT 1，末尾保留 ORDER BY 且不加分号。
WITH detail AS (
    -- 月度明细已通过上游准入。本年累计直接使用上游 YTD 明细，期间编号记为 0。
    SELECT d.workshop_name,
           CASE WHEN d.period_type = 'YTD' THEN 0 ELSE MONTH(d.stat_period) END AS period_month,
           d.deviation_status
    FROM ads_maf_xdl.ads_qos_jdy_auxiliary_material_quota_analysis_d_full d
    WHERE d.ds = '99991231'
      AND d.stat_period BETWEEN MAKEDATE(YEAR(CURRENT_DATE()), 1) AND CURRENT_DATE()
      AND d.period_type IN ('YTD', 'MONTH')
      AND d.workshop_name <> ''
),
period_metrics AS (
    -- 分母是该期间的定额配置记录数，分子是其中标记为已超差的记录数。
    -- 按期间汇总时以空车间标识总体，未取到任何明细时也保留总体行。
    SELECT d.workshop_name,
           d.period_month,
           COUNT(*) AS analysis_qty,
           SUM(CASE WHEN d.deviation_status = '已超差' THEN 1 ELSE 0 END) AS over_tolerance_qty
    FROM detail d
    GROUP BY GROUPING SETS ((d.workshop_name, d.period_month), (d.period_month))
    UNION ALL
    SELECT NULL, NULL, NULL, NULL
),
workshop_wide AS (
    -- 将月度指标展成超差数/满足分析条件数文本，无明细的月份保持为空。
    SELECT m.workshop_name,
           MAX(CASE WHEN m.period_month = 0 THEN m.analysis_qty END) AS ytd_analysis_qty,
           MAX(CASE WHEN m.period_month = 0 THEN m.over_tolerance_qty END) AS ytd_over_tolerance_qty,
           MAX(CASE WHEN m.period_month = 1 THEN m.month_fraction END) AS m01_month,
           MAX(CASE WHEN m.period_month = 2 THEN m.month_fraction END) AS m02_month,
           MAX(CASE WHEN m.period_month = 3 THEN m.month_fraction END) AS m03_month,
           MAX(CASE WHEN m.period_month = 4 THEN m.month_fraction END) AS m04_month,
           MAX(CASE WHEN m.period_month = 5 THEN m.month_fraction END) AS m05_month,
           MAX(CASE WHEN m.period_month = 6 THEN m.month_fraction END) AS m06_month,
           MAX(CASE WHEN m.period_month = 7 THEN m.month_fraction END) AS m07_month,
           MAX(CASE WHEN m.period_month = 8 THEN m.month_fraction END) AS m08_month,
           MAX(CASE WHEN m.period_month = 9 THEN m.month_fraction END) AS m09_month,
           MAX(CASE WHEN m.period_month = 10 THEN m.month_fraction END) AS m10_month,
           MAX(CASE WHEN m.period_month = 11 THEN m.month_fraction END) AS m11_month,
           MAX(CASE WHEN m.period_month = 12 THEN m.month_fraction END) AS m12_month
    FROM (
        SELECT workshop_name,
               period_month,
               analysis_qty,
               over_tolerance_qty,
               CONCAT(CAST(over_tolerance_qty AS STRING), '/', CAST(analysis_qty AS STRING)) AS month_fraction
        FROM period_metrics
    ) m
    GROUP BY m.workshop_name
),
workshop_remarks AS (
    -- 正常每个车间一条备注。存在重复时使用 ID 最大的一整行，保证备注和回写 ID 一致。
    SELECT r.ID,
           r.WORKSHOP_NAME,
           r.REMARK_YTD,
           r.REMARK_M01,
           r.REMARK_M02,
           r.REMARK_M03,
           r.REMARK_M04,
           r.REMARK_M05,
           r.REMARK_M06,
           r.REMARK_M07,
           r.REMARK_M08,
           r.REMARK_M09,
           r.REMARK_M10,
           r.REMARK_M11,
           r.REMARK_M12,
           ROW_NUMBER() OVER (PARTITION BY r.WORKSHOP_NAME ORDER BY r.ID DESC) AS row_no
    FROM ads_maf_xdl.qos_auxiliary_material_quota_analysis_remark r
)
-- 车间按 ADS 名称排序并生成序号，总体排在最后。
SELECT ROW_NUMBER() OVER (
           ORDER BY CASE WHEN m.workshop_name IS NULL THEN 1 ELSE 0 END, m.workshop_name
       ) AS SEQ_NO,
       COALESCE(m.workshop_name, '总体') AS WORKSHOP_NAME,
       COALESCE(m.ytd_analysis_qty, 0) AS YTD_ANALYSIS_QTY,
       COALESCE(m.ytd_over_tolerance_qty, 0) AS YTD_OVER_TOLERANCE_QTY,
       CAST(ROUND( m.ytd_over_tolerance_qty / NULLIF(m.ytd_analysis_qty, 0), 6)
            AS DECIMAL(18, 6)) AS YTD_OVER_TOLERANCE_RATE,
       m.m01_month AS M01_MONTH,
       m.m02_month AS M02_MONTH,
       m.m03_month AS M03_MONTH,
       m.m04_month AS M04_MONTH,
       m.m05_month AS M05_MONTH,
       m.m06_month AS M06_MONTH,
       m.m07_month AS M07_MONTH,
       m.m08_month AS M08_MONTH,
       m.m09_month AS M09_MONTH,
       m.m10_month AS M10_MONTH,
       m.m11_month AS M11_MONTH,
       m.m12_month AS M12_MONTH,
       r.ID AS REMARK_ID,
       r.REMARK_YTD AS REMARK_YTD,
       r.REMARK_M01 AS REMARK_M01,
       r.REMARK_M02 AS REMARK_M02,
       r.REMARK_M03 AS REMARK_M03,
       r.REMARK_M04 AS REMARK_M04,
       r.REMARK_M05 AS REMARK_M05,
       r.REMARK_M06 AS REMARK_M06,
       r.REMARK_M07 AS REMARK_M07,
       r.REMARK_M08 AS REMARK_M08,
       r.REMARK_M09 AS REMARK_M09,
       r.REMARK_M10 AS REMARK_M10,
       r.REMARK_M11 AS REMARK_M11,
       r.REMARK_M12 AS REMARK_M12
FROM workshop_wide m
LEFT JOIN workshop_remarks r
       ON r.WORKSHOP_NAME = COALESCE(m.workshop_name, '总体')
      AND r.row_no = 1
ORDER BY SEQ_NO

-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/铝水管理/铝水管理
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: c4bca4fb-3fbe-49b2-b40f-dbb0e03c31a0
-- params: 
-- tables: ads_maf_xdl.ads_qos_molten_aluminum_deviation_analysis_d_full

SELECT
    t.period_type,
    t.analysis_type,
    t.base_code,
    t.workshop_name,
    t.pressure_type,

    CASE
        WHEN UPPER(TRIM(t.period_type)) = 'YTD'
            THEN 'YTD'
        WHEN LOWER(TRIM(t.period_type)) = 'month'
            THEN CONCAT(
                CAST(YEAR(t.stat_month) AS STRING), '年',
                CAST(MONTH(t.stat_month) AS STRING), '月'
            )
        WHEN UPPER(TRIM(t.period_type)) = 'LAST_YEAR'
            THEN CONCAT(CAST(YEAR(t.stat_month) AS STRING), '年')
        ELSE DATE_FORMAT(t.stat_month, '%Y-%m-%d')
    END AS stat_month,

    t.stat_month AS stat_month_raw,
    t.actual_weight,
    t.theoretical_weight,
    t.deviation_weight,
    t.deviation_rate,
    t.control_standard,
    t.control_standard_desc,
    t.job_name,
    t.batch_dt,
    t.ds,

    -- === 合并后的排序字段 ===
    (
        CASE
            WHEN UPPER(TRIM(t.period_type)) = 'LAST_YEAR' THEN 1
            WHEN UPPER(TRIM(t.period_type)) = 'YTD'       THEN 2
            WHEN LOWER(TRIM(t.period_type)) = 'month'     THEN 3
            ELSE 9
        END
    ) * 100000000
    + CAST(DATE_FORMAT(t.stat_month, '%Y%m') AS INT) AS period_sort,
      CASE
        WHEN ABS(t.deviation_rate) * 100 >= CAST(t.control_standard AS DECIMAL(18, 6))
            THEN 'red'
        ELSE 'green'
    END AS deviation_color

FROM ads_maf_xdl.ads_qos_molten_aluminum_deviation_analysis_d_full t

WHERE LOWER(TRIM(t.period_type)) <> 'month'
   OR YEAR(t.stat_month) = YEAR(CURRENT_DATE)

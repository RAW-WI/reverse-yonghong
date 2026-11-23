-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/铝水管理/铝水管理_明细
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: baad4abb-3613-429a-9f6c-715a206279fb
-- params: stat_month
-- tables: ads_maf_xdl.ads_qos_molten_aluminum_deviation_analysis_d_full

-- 日期参数 stat_month：查询所选月份；未传参数时默认查询上个月。
WITH selected_month AS (
    -- 步骤1：优先取日期参数，并归到月初；未传参数时取当前日期的上个月月初。
    SELECT DATE_TRUNC(
        COALESCE(
            <stat_month>
              CAST(date_format(?{stat_month}, 'yyyy-MM-dd') AS DATE),
            </stat_month>
            DATE_SUB(CURRENT_DATE(), INTERVAL 1 MONTH)
        ),
        'month'
    ) AS month_start
),
source_data AS (
    -- 步骤2：读取所选年份1月至所选月份的固定分区数据，排除上游预计算的YTD。
    -- 上游YTD只对应其当前累计截止月，不能直接用于历史月份查询。
    SELECT
        t.period_type,
        t.analysis_type,
        t.base_code,
        t.workshop_name,
        t.pressure_type,
        t.stat_month,
        t.actual_weight,
        t.theoretical_weight,
        t.deviation_weight,
        t.deviation_rate,
        t.control_standard,
        t.control_standard_desc,
        t.job_name,
        t.batch_dt,
        t.ds,
        s.month_start
    FROM ads_maf_xdl.ads_qos_molten_aluminum_deviation_analysis_d_full t
    CROSS JOIN selected_month s
    WHERE t.ds = '99991231'
      AND UPPER(TRIM(t.period_type)) <> 'YTD'
      AND t.stat_month >= DATE_TRUNC(s.month_start, 'year')
      AND t.stat_month < DATE_ADD(s.month_start, INTERVAL 1 MONTH)
),
period_data AS (
    -- 步骤3：保留所选月份已有的非YTD记录及原始指标。
    SELECT
        period_type,
        analysis_type,
        base_code,
        workshop_name,
        pressure_type,
        stat_month,
        actual_weight,
        theoretical_weight,
        deviation_weight,
        deviation_rate,
        control_standard,
        control_standard_desc,
        job_name,
        batch_dt,
        ds
    FROM source_data
    WHERE stat_month >= month_start

    UNION ALL

    -- 步骤4：仅汇总MONTH明细，生成所选年份1月至所选月的累计行。
    -- 按原分析类型及基地/车间/高低压维度汇总，不能将已有累计行再次计入。
    -- 偏差率沿用上游口径：先汇总重量，再计算比率；理论重量为0时返回NULL。
    SELECT
        'YTD' AS period_type,
        analysis_type,
        base_code,
        workshop_name,
        pressure_type,
        month_start AS stat_month,
        SUM(actual_weight) AS actual_weight,
        SUM(theoretical_weight) AS theoretical_weight,
        CAST(SUM(actual_weight) - SUM(theoretical_weight) AS DECIMAL(18, 4)) AS deviation_weight,
        CAST(
            (SUM(actual_weight) - SUM(theoretical_weight)) / NULLIF(SUM(theoretical_weight), 0)
            AS DECIMAL(18, 6)
        ) AS deviation_rate,
        MAX(control_standard) AS control_standard,
        MAX(control_standard_desc) AS control_standard_desc,
        MAX(job_name) AS job_name,
        MAX(batch_dt) AS batch_dt,
        '99991231' AS ds
    FROM source_data
    WHERE UPPER(TRIM(period_type)) = 'MONTH'
    GROUP BY
        analysis_type,
        base_code,
        workshop_name,
        pressure_type,
        month_start
)
-- 步骤5：保留原输出字段顺序，累计行展示为“所选年份1月-所选月”。
SELECT
    t.period_type,                        -- ✅ 保持原样，不做格式化
    t.analysis_type,
    t.base_code,
    t.workshop_name,
    t.pressure_type,
    -- stat_month：按 period_type 分支格式化
    CASE
        WHEN UPPER(TRIM(t.period_type)) = 'YTD'
            THEN CONCAT(CAST(YEAR(t.stat_month) AS VARCHAR), '年1月-',
                        CAST(MONTH(t.stat_month) AS VARCHAR), '月')
        WHEN LOWER(TRIM(t.period_type)) = 'month'
            THEN CONCAT(CAST(YEAR(t.stat_month) AS VARCHAR), '年',
                        CAST(MONTH(t.stat_month) AS VARCHAR), '月')
        ELSE DATE_FORMAT(t.stat_month, '%Y-%m-%d')
    END                                   AS stat_month,
    t.stat_month                          AS stat_month_raw,   -- 保留原始日期，供排序/计算
    t.actual_weight,
    t.theoretical_weight,
    t.deviation_weight,
    t.deviation_rate,
    t.control_standard,
    t.control_standard_desc,
    t.job_name,
    t.batch_dt,
    t.ds
FROM period_data t
ORDER BY t.stat_month DESC, t.period_type

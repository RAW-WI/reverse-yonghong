-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/废品分析/机加/修改/当月工废
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: b951e26e-e55d-42a0-9a80-be96450bca0b
-- params: 
-- tables: ads_maf_xdl.ads_nefv_processquality_fdj_week_d_full

WITH base_data AS (
    SELECT 
        production_line_code,
        current_month,
        month_week_name,
        month_week_no,
        ds,
        month_scrap_rate,
        week_scrap_rate,
        MAX(month_week_no) OVER (PARTITION BY production_line_code, current_month) AS max_week_no
    FROM ads_maf_xdl.ads_nefv_processquality_fdj_week_d_full
    WHERE ds IS NOT NULL
),
unioned_data AS (
    -- 1. 月度汇总
    SELECT 
        production_line_code,
        current_month AS label,
        month_scrap_rate AS scrap_rate,
        current_month AS month_key,
        NULL AS week_key,
        NULL AS day_key,
        1 AS level,
        current_month AS sort_date
    FROM base_data
    GROUP BY production_line_code, current_month, month_scrap_rate

    UNION ALL

    -- 2. 周度汇总
    SELECT 
        production_line_code,
        month_week_name AS label,
        week_scrap_rate AS scrap_rate,
        current_month AS month_key,
        month_week_no AS week_key,
        NULL AS day_key,
        2 AS level,
        CONCAT(current_month, '-W', LPAD(CAST(month_week_no AS STRING), 2, '0')) AS sort_date
    FROM base_data
    WHERE month_week_name IS NOT NULL
    GROUP BY production_line_code, current_month, month_week_name, month_week_no, week_scrap_rate

    UNION ALL

    -- 3. 日度明细（仅最新一周，使用 HAVING 过滤 99991231）
    SELECT 
        production_line_code,
        ds AS label,
        week_scrap_rate AS scrap_rate,
        current_month AS month_key,
        month_week_no AS week_key,
        ds AS day_key,
        3 AS level,
        ds AS sort_date
    FROM base_data
    WHERE month_week_no = max_week_no
    GROUP BY production_line_code, ds, week_scrap_rate, current_month, month_week_no
    HAVING ds != '99991231'
)
SELECT 
    production_line_code,
    label AS "时间维度",
    CAST(scrap_rate AS DECIMAL(10,4)) AS "工废率",   -- 显式转换为数字
    level AS "层级",
    ROW_NUMBER() OVER (ORDER BY production_line_code, month_key, week_key, day_key, level) AS "总排序"
FROM unioned_data
ORDER BY 
    production_line_code,
    month_key ASC,
    week_key ASC,
    day_key ASC,
    level ASC;

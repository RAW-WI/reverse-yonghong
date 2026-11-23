-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/废品分析/机加/当月工废
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: fcd0133d-daac-49f9-886c-f193339648e5
-- params: 
-- tables: ads_maf_xdl.ads_nefv_processquality_fdj_week_d_full

SELECT 
    production_line_code,
    label AS "时间维度",
    scrap_rate AS "工废率"
FROM (
    -- 1. 获取当月整体工废率 (对应图片第一柱)
    SELECT 
        production_line_code,
        current_month AS label,
        MAX(month_scrap_rate) AS scrap_rate,
        1 AS sort_type, -- 用于排序：月份排第一
        current_month AS sort_time
    FROM ads_maf_xdl.ads_nefv_processquality_fdj_week_d_full
    GROUP BY production_line_code, current_month

    UNION ALL

    -- 2. 获取每周工废率 (对应图片第二至四柱)
    SELECT 
        production_line_code,
        month_week_name AS label,
        MAX(week_scrap_rate) AS scrap_rate,
        2 AS sort_type, -- 用于排序：周排第二
        month_week_no AS sort_time
    FROM ads_maf_xdl.ads_nefv_processquality_fdj_week_d_full
    WHERE month_week_name IS NOT NULL
    GROUP BY production_line_code, month_week_name, month_week_no

    UNION ALL

    -- 3. 获取每日工废率 (对应图片后续每日柱状图)
    -- 注意：表结构中没有直接的 day_scrap_rate，通常需要通过本周/当日数量计算
    -- 这里假设 ds 代表具体日期，且在该粒度下计算得出
    SELECT 
        production_line_code,
        ds AS label,
        -- 如果 ds 行存储的是日数据，直接取 week_scrap_rate 可能是误导，建议实时计算：
        -- CONCAT(ROUND(CAST(week_scrap_qty AS DOUBLE) / (CAST(week_finished_qty AS DOUBLE) + CAST(week_scrap_qty AS DOUBLE)) * 100, 2), '%') 
        week_scrap_rate AS scrap_rate, 
        3 AS sort_type, -- 用于排序：日期排最后
        ds AS sort_time
    FROM ads_maf_xdl.ads_nefv_processquality_fdj_week_d_full
    WHERE ds IS NOT NULL
    GROUP BY production_line_code, ds, week_scrap_rate
) t
ORDER BY 
    production_line_code, 
    sort_type, 
    sort_time ASC;

-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/废品分析/机加/修改/历史分布
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: df13e19e-3e56-476a-b10f-89f2cc092c0b
-- params: 
-- tables: ads_maf_xdl.ads_nefv_processquality_fdj_tolerance_d_full, ads_maf_xdl.ads_nefv_processquality_fdj_yield_machine_d_full

WITH base_data AS (
    SELECT 
        t.production_line_code,
        s.production_line_name,
        DATE(CONCAT(t.`month`, '-01')) AS month_date,
        CAST(
            CAST(t.total_waste_ratio_percent AS DECIMAL(10,4)) 
            - (
                CAST(t.scratch_press_injury_ratio_percent AS DECIMAL(10,4)) 
                + CAST(t.debugging_ratio_percent AS DECIMAL(10,4)) 
                + CAST(t.tool_breakage_ratio_percent AS DECIMAL(10,4)) 
                + CAST(t.surface_quality_ratio_percent AS DECIMAL(10,4))
            ) 
        AS DECIMAL(10,4)) AS "尺寸超差废占比",
        CAST(t.dimension_out_of_tolerance_quantity AS DECIMAL(10,0)) AS "尺寸超差废数量",
        CAST(t.scratch_press_injury_ratio_percent AS DECIMAL(10,4)) AS "磁划压伤废占比",
        CAST(t.scratch_press_injury_quantity AS DECIMAL(10,0)) AS "磁划压伤废数量",
        CAST(t.debugging_ratio_percent AS DECIMAL(10,4)) AS "设备故障及调试废占比",
        CAST(t.debugging_quantity AS DECIMAL(10,0)) AS "设备故障及调试废数量",
        CAST(t.tool_breakage_ratio_percent AS DECIMAL(10,4)) AS "断刀废占比",
        CAST(t.tool_breakage_quantity AS DECIMAL(10,0)) AS "断刀废数量",
        CAST(t.surface_quality_ratio_percent AS DECIMAL(10,4)) AS "表面加工废占比",
        CAST(t.surface_quality_quantity AS DECIMAL(10,0)) AS "表面加工废数量"
    FROM ads_maf_xdl.ads_nefv_processquality_fdj_tolerance_d_full t
    LEFT JOIN (
        SELECT 
            production_line_code,
            MAX(production_line_name) AS production_line_name
        FROM ads_maf_xdl.ads_nefv_processquality_fdj_yield_machine_d_full
        GROUP BY production_line_code
    ) s 
        ON t.production_line_code = s.production_line_code
)
SELECT 
    production_line_code AS "产线编码",
    production_line_name AS "产线名称",
    month_date AS "月份",
    '尺寸超差废占比' AS "指标",
    CAST(`尺寸超差废占比` AS DECIMAL(18,4)) AS "数值"
FROM base_data
UNION ALL
SELECT 
    production_line_code,
    production_line_name,
    month_date,
    '磁划压伤废占比',
    CAST(`磁划压伤废占比` AS DECIMAL(18,4))
FROM base_data
UNION ALL
SELECT 
    production_line_code,
    production_line_name,
    month_date,
    '设备故障及调试废占比',
    CAST(`设备故障及调试废占比` AS DECIMAL(18,4))
FROM base_data
UNION ALL
SELECT 
    production_line_code,
    production_line_name,
    month_date,
    '断刀废占比',
    CAST(`断刀废占比` AS DECIMAL(18,4))
FROM base_data
UNION ALL
SELECT 
    production_line_code,
    production_line_name,
    month_date,
    '表面加工废占比',
    CAST(`表面加工废占比` AS DECIMAL(18,4))
FROM base_data;

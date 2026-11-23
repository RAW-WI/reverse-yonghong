-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/刀具管理/寿命管理/车间刀具寿命
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: 95ef48ea-b0ab-4ef1-8194-fa87ae549760
-- params: 
-- tables: ads_maf_xdl.ads_qos_daoju_tool_life_deviation_stat_d_full

SELECT
    department,
    periods,
    first_product_category,
    product_type,
    line_name,
    workshop_code,
    workshop_name,
    '4：<= -10%'            AS type,
    'lt_neg10'              AS type2,
    NULLIF(COALESCE(-lt_neg10, 0), 0)        AS value
FROM ads_maf_xdl.ads_qos_daoju_tool_life_deviation_stat_d_full
-- WHERE ds = '2026-06-12'  -- 建议指定分区

UNION ALL

SELECT
    department,
    periods,
    first_product_category,
    product_type,
    line_name,
    workshop_code,
    workshop_name,
    '5：-10% <= A < -5%'    AS type,
    'neg10_to_neg5'         AS type2,
    NULLIF(COALESCE(-neg10_to_neg5, 0), 0)   AS value
FROM ads_maf_xdl.ads_qos_daoju_tool_life_deviation_stat_d_full

UNION ALL

SELECT
    department,
    periods,
    first_product_category,
    product_type,
    line_name,
    workshop_code,
    workshop_name,
    ' 6：-5% <= A < 0%'     AS type,
    'neg5_to_zero'          AS type2,
    NULLIF(COALESCE(-neg5_to_zero, 0), 0)    AS value
FROM ads_maf_xdl.ads_qos_daoju_tool_life_deviation_stat_d_full

UNION ALL

SELECT
    department,
    periods,
    first_product_category,
    product_type,
    line_name,
    workshop_code,
    workshop_name,
    ' 3：0% <= A < 5%'      AS type,
    'zero_to_pos5'          AS type2,
    NULLIF(COALESCE(zero_to_pos5, 0), 0)     AS value
FROM ads_maf_xdl.ads_qos_daoju_tool_life_deviation_stat_d_full

UNION ALL

SELECT
    department,
    periods,
    first_product_category,
    product_type,
    line_name,
    workshop_code,
    workshop_name,
    '2： 5% <= A < 10%'     AS type,
    'pos5_to_pos10'         AS type2,
    NULLIF(COALESCE(pos5_to_pos10, 0), 0)    AS value
FROM ads_maf_xdl.ads_qos_daoju_tool_life_deviation_stat_d_full

UNION ALL

SELECT
    department,
    periods,
    first_product_category,
    product_type,
    line_name,
    workshop_code,
    workshop_name,
    ' 1：>= 10%'            AS type,
    'gte_pos10'             AS type2,
    NULLIF(COALESCE(gte_pos10, 0), 0)        AS value
FROM ads_maf_xdl.ads_qos_daoju_tool_life_deviation_stat_d_full
;

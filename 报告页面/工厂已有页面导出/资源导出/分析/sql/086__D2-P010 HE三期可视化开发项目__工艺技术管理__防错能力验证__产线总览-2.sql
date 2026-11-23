-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/防错能力验证/产线总览-2
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: ff6d8d37-554b-4d8b-9c29-696b42eaa56f
-- params: 
-- tables: ads_maf_xdl.ads_qos_nefv_jdy_dispatch_verification_overview_d_full

SELECT
    workshop_name,
    line_name,
    year_month,
    '当月完成数' AS count_type,
    'green' as color,
    COALESCE(month_ok_count, 0) AS count_val,
    job_name,
    batch_dt,
    ds
FROM ads_maf_xdl.ads_qos_nefv_jdy_dispatch_verification_overview_d_full

UNION ALL

SELECT
    workshop_name,
    line_name,
    year_month,
    '当年提前完成' AS count_type,
    'blue' as color,
    COALESCE(year_ok_count, 0) AS count_val,
    job_name,
    batch_dt,
    ds
FROM ads_maf_xdl.ads_qos_nefv_jdy_dispatch_verification_overview_d_full

UNION ALL

SELECT
    workshop_name,
    line_name,
    year_month,
    '当月未完成' AS count_type,
    'red' as color,
    COALESCE(ng_count, 0) AS count_val,
    job_name,
    batch_dt,
    ds
FROM ads_maf_xdl.ads_qos_nefv_jdy_dispatch_verification_overview_d_full;

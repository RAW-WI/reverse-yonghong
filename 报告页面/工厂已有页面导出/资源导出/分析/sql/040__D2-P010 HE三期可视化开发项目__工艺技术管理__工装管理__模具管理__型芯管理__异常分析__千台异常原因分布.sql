-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/模具管理/型芯管理/异常分析/千台异常原因分布
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: f082f8a3-7ded-4922-a214-fdc851cec3f4
-- params: 
-- tables: ads_maf_xdl.ads_qos_jdy_mold_core_anomaly_analysis_d_full

SELECT
    -- 维度字段
    data_year AS data_year, 
    concat(data_month,'月') AS data_month,
    concat(data_year,'年',data_month,'月') AS year_month,
    str_to_date(concat(data_year, lpad(data_month, 2, '0'), '01'), '%Y%m%d') as ym,
    workshop_name AS workshop_name,
    mold_type AS mold_type,
    machine_model AS machine_model,
    mold_archives_no AS mold_archives_no,
    exception_reason AS exception_reason,
    -- 度量字段
    avg(cost_price) AS total_anomaly_cost,
    COUNT(1) AS anomaly_count
FROM
    ads_maf_xdl.ads_qos_jdy_mold_core_anomaly_analysis_d_full
--     where exception_reason is not null
GROUP BY
    data_year,
    data_month,
    workshop_name,
    mold_type,
    machine_model,
    mold_archives_no,
    exception_reason
ORDER BY
    data_year ASC,
    data_month ASC,
    workshop_name ASC,
    mold_type ASC,
    machine_model ASC,
    exception_reason ASC;

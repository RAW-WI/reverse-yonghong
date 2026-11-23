-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/废品分析/铸造/产线纵向对比
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: 8bd454e7-9091-429c-89f7-475401beb617
-- params: 
-- tables: ads_maf_xdl.ads_ods_mid_quality_entry_failure_mode_rate_d_full

-- 年度汇总
SELECT 
    LEFT(year_month, 4) AS `年月`,
    line_name AS `产线`,
    failure_mode,
    SUM(scrap_count) AS scrap_count,
    SUM(output_count) AS output_count,
    ROUND(SUM(scrap_count) / SUM(output_count), 4) AS `内废率`
FROM ads_maf_xdl.ads_ods_mid_quality_entry_failure_mode_rate_d_full 
GROUP BY LEFT(year_month, 4), line_name, failure_mode

UNION ALL

-- 月度明细
SELECT 
    year_month AS `年月`,
    line_name AS `产线`,
    failure_mode,
    scrap_count,
    output_count,
    ROUND(scrap_count / output_count, 4) AS `内废率`
FROM ads_maf_xdl.ads_ods_mid_quality_entry_failure_mode_rate_d_full 
WHERE year_month >= DATE_FORMAT(DATE_SUB(CURRENT_DATE, INTERVAL 6 MONTH), '%Y-%m')

ORDER BY `年月`, `产线`, failure_mode;

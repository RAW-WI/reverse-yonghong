-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/废品分析/机加/修改/工废总览
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: aa43238e-2d94-4a05-a095-14285abab09a
-- params: 
-- tables: ads_maf_liangjiang_he3.ads_nefv_processquality_fdj_yield_machine_d_full

SELECT
    production_line_name,
    CAST(processing_scrap_rate AS DECIMAL(10,4)),
    workshop,
    time_year_month
FROM ads_maf_liangjiang_he3.ads_nefv_processquality_fdj_yield_machine_d_full
ORDER BY workshop,production_line_name

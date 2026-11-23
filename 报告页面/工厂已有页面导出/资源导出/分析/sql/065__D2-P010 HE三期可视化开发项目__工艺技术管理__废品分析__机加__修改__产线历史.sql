-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/废品分析/机加/修改/产线历史
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: 91348e66-3ff0-4acf-bb37-04017990d404
-- params: 
-- tables: ads_maf_xdl.ads_nefv_processquality_fdj_yield_machine_d_full

SELECT 
    production_line_code,
    production_line_name,
    time_year_month AS "月份",
    processing_scrap_rate AS "工废率"
FROM (
    SELECT 
        production_line_code,
        production_line_name,
        time_year_month,
        processing_scrap_rate,
        ROW_NUMBER() OVER(PARTITION BY production_line_code ORDER BY time_year_month DESC) as rn
    FROM ads_maf_xdl.ads_nefv_processquality_fdj_yield_machine_d_full
    WHERE ds = (SELECT MAX(ds) FROM ads_maf_xdl.ads_nefv_processquality_fdj_yield_machine_d_full) -- 这里之前少了一个括号
) t
WHERE rn <= 4
ORDER BY production_line_code, time_year_month ASC

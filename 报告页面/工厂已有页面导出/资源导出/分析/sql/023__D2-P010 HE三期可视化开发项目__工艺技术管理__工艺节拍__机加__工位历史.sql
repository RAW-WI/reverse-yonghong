-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工艺节拍/机加/工位历史
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: c7189bc8-8fec-4d85-a47c-4f7c42bf3861
-- params: 
-- tables: ads_maf_xdl.ads_he3mes_prc_pmc_mid_jph_rec_proc_all_d_inc

SELECT
    workstation_code as WORKSTATION_NAME,
    ROUND(AVG(NOW_LOOP_DATE - load_time), 2) AS '工位节拍',
    ROUND(AVG(load_time), 2) AS '上下料节拍',
    MAX(NOW_LOOP_DATE) AS now_loop_date,
    DATE(creation_date) AS creation_date         
FROM
    ads_maf_xdl.ads_he3mes_prc_pmc_mid_jph_rec_proc_all_d_inc
WHERE
    WORKSHOP_NAME = '机加三车间'
    -- AND IS_DELETE = 0
    AND NOW_LOOP_DATE IS NOT NULL
    AND workstation_code IS NOT NULL
    AND load_time IS NOT NULL
GROUP BY
    workstation_code,
    DATE(creation_date)                        
    ORDER BY creation_date DESC

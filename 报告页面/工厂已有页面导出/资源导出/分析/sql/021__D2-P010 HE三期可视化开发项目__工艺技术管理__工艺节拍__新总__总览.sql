-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工艺节拍/新总/总览
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: 7e027863-3fb8-4bfd-836a-b1d57e388356
-- params: 
-- tables: ads_maf_xdl.ads_nefv_mes_prc_pmc_tracking_record_avidetail_m_t_d_inc

SELECT 
    workshop_name, 
    line_name,
    ROUND(SUM(pass_rate) / COUNT(*), 2)*100  AS pass_rate
FROM 
    ads_maf_xdl.ads_nefv_mes_prc_pmc_tracking_record_avidetail_m_t_d_inc 
GROUP BY 
    workshop_name,line_name

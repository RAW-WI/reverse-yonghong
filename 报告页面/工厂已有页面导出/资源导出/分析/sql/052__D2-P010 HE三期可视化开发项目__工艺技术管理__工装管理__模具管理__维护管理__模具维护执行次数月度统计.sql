-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/模具管理/维护管理/模具维护执行次数月度统计
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: 54634c8a-f40b-4413-be0b-394d81d058fe
-- params: 
-- tables: ads_maf_xdl.ads_qos_moju_mold_maintain_month_stat_d_full

SELECT *
FROM ads_maf_xdl.ads_qos_moju_mold_maintain_month_stat_d_full
WHERE 
    -- 最近6个月的起点
    year_month >= DATE_FORMAT(DATE_SUB(CURDATE(), INTERVAL 6 MONTH), '%Y-%m')
    -- 不包含当前月
    AND year_month < DATE_FORMAT(CURDATE(), '%Y-%m')
ORDER BY year_month DESC;

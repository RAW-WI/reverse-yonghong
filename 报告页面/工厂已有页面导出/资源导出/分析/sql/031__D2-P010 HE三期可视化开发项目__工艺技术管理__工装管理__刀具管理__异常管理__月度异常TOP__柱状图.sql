-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/刀具管理/异常管理/月度异常TOP/柱状图
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: 26c70491-8e37-4286-9d21-9cb6c17d4e81
-- params: 
-- tables: ads_maf_xdl.ads_qos_daoju_changane_chengben_d_full

SELECT 
    line_code,
    bom_number,
    stat_year,
    stat_month,
    year_month,
    abnormal_change_num,
    abnormal_cost_total,
    bom_name,
    ds,
    CASE 
        WHEN DENSE_RANK() OVER (
            PARTITION BY bom_number, year_month 
            ORDER BY abnormal_change_num DESC
        ) = 2 THEN 1 
        ELSE 0 
    END AS is_max_abnormal_change_num,
    CASE 
        WHEN DENSE_RANK() OVER (
            PARTITION BY bom_number, year_month 
            ORDER BY abnormal_cost_total DESC
        ) = 2 THEN 1 
        ELSE 0 
    END AS is_max_abnormal_cost_total
FROM ads_maf_xdl.ads_qos_daoju_changane_chengben_d_full

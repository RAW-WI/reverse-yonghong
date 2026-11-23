-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/防错能力验证/防错能力验证问题数
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: 128539b5-c912-4a67-88ef-f63706f0ee1a
-- params: 
-- tables: ads_maf_xdl.ads_qos_nefv_jdy_dispatch_verification_issues_d_full

SELECT 
    *,
    CASE 
        WHEN `type` = 'year' THEN CAST(COALESCE(ng_issue_count, 0) AS BIGINT)
        ELSE 0 
    END AS year_count,
    CASE 
        WHEN `type` = 'month' THEN CAST(COALESCE(ng_issue_count, 0) AS BIGINT)
        ELSE 0 
    END AS month_count
FROM ads_maf_xdl.ads_qos_nefv_jdy_dispatch_verification_issues_d_full;

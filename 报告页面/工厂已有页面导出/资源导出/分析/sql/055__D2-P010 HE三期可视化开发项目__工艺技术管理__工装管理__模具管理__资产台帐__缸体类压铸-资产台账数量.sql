-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/模具管理/资产台帐/缸体类压铸-资产台账数量
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: c09ccd43-80a5-42c2-ac3d-686bba41209f
-- params: 
-- tables: ads_maf_xdl.ads_qos_f_tooling_asset_ledger_statistics_d_full

    SELECT 
        residual_rate_range, 
        CAST(greater_quantity AS DECIMAL(20,6)) as quantity,
        '是' as is_share
    FROM ads_maf_xdl.ads_qos_f_tooling_asset_ledger_statistics_d_full 
    WHERE data_type =  '缸体类压铸-资产台账数量'
    
    UNION ALL
    
    SELECT 
        residual_rate_range, 
        CAST(less_quantity AS DECIMAL(20,6)) as quantity,
        '否' as is_share
    FROM ads_maf_xdl.ads_qos_f_tooling_asset_ledger_statistics_d_full 
    WHERE data_type =  '缸体类压铸-资产台账数量'

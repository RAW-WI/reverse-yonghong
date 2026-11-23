-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/废品分析/机加/历史分布
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: 90ea3277-1e62-434b-b137-03272ebf9553
-- params: 
-- tables: ads_maf_xdl.ads_nefv_processquality_fdj_tolerance_d_full

SELECT 
production_line_code,
    `month` AS "月份",
    -- 1. 尺寸超差 (蓝色)
    dimension_out_of_tolerance_ratio_percent AS "尺寸超差废占比",
    dimension_out_of_tolerance_quantity AS "尺寸超差废数量",
    -- 2. 磁划压伤 (绿色 - 对应表中 scratch_press_injury)
    scratch_press_injury_ratio_percent AS "磁划压伤废占比",
    scratch_press_injury_quantity AS "磁划压伤废数量",
    -- 3. 设备故障及调试 (黄色 - 对应表中 debugging)
    debugging_ratio_percent AS "设备故障及调试废占比",
    debugging_quantity AS "设备故障及调试废数量",
    -- 4. 断刀废 (红色 - 对应表中 tool_breakage)
    tool_breakage_ratio_percent AS "断刀废占比",
    tool_breakage_quantity AS "断刀废数量",
    -- 5. 表面加工废 (青色 - 对应表中 surface_quality)
    surface_quality_ratio_percent AS "表面加工废占比",
    surface_quality_quantity AS "表面加工废数量",
    -- 6. 其他原因 (灰色 - 通常为总数减去已知项，或表结构中未显式列出的剩余部分)
    -- 如果表中没有直接的 'other' 字段，通常在前端计算，或通过总废料减去以上各项
    CAST(total_waste_ratio_percent AS DECIMAL(10,4)) 
        - (CAST(dimension_out_of_tolerance_ratio_percent AS DECIMAL(10,4)) 
         + CAST(scratch_press_injury_ratio_percent AS DECIMAL(10,4)) 
         + CAST(debugging_ratio_percent AS DECIMAL(10,4)) 
         + CAST(tool_breakage_ratio_percent AS DECIMAL(10,4)) 
         + CAST(surface_quality_ratio_percent AS DECIMAL(10,4))) AS "其他原因占比"
FROM 
    ads_maf_xdl.ads_nefv_processquality_fdj_tolerance_d_full
-- WHERE 
    -- `month` IN ('2025年01月', '2025年02月', '2025年03月', '2025年04月')
-- ORDER BY 
  --  `month` ASC;

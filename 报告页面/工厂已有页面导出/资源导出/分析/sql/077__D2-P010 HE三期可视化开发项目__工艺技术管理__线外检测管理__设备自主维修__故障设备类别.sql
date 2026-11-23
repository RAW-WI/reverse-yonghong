-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/线外检测管理/设备自主维修/故障设备类别
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: c1a00967-0989-4b0d-b2fc-f3f6fc344fee
-- params: 
-- tables: ads_maf_xdl.ads_qos_nefv_jdy_fault_repair_report_d_full

-- 设备自主维修-图表3：故障设备类别（升序）
WITH base_filtered AS (
  SELECT
    t.equipment_code,
    t.equipment_type,
    t.lab_name,
    t.report_time,
    t.fault_handler
  FROM ads_maf_xdl.ads_qos_nefv_jdy_fault_repair_report_d_full t
  WHERE t.ds = '99991231'
    AND t.report_time IS NOT NULL
    AND TRIM(t.report_time) <> ''
)
SELECT
  b.equipment_type AS `故障设备类别`,
  COUNT(1) AS `设备故障数`
FROM base_filtered b
WHERE b.equipment_type IS NOT NULL
  AND TRIM(b.equipment_type) <> ''
GROUP BY
  b.equipment_type
ORDER BY
  `设备故障数` ASC,
  `故障设备类别` ASC;

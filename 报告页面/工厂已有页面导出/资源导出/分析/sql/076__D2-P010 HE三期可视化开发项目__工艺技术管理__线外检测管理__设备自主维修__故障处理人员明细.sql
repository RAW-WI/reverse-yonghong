-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/线外检测管理/设备自主维修/故障处理人员明细
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: 6144386d-15ae-4b06-b6aa-1fc21802a191
-- params: 
-- tables: ads_maf_xdl.ads_qos_nefv_jdy_fault_repair_report_d_full

-- 设备自主维修-图表4：故障处理人员明细（升序）
WITH base_filtered AS (
  SELECT
    t.fault_handler,
    t.lab_name,
    t.report_time,
    t.equipment_code
  FROM ads_maf_xdl.ads_qos_nefv_jdy_fault_repair_report_d_full t
  WHERE t.ds = '99991231'
    AND t.report_time IS NOT NULL
    AND TRIM(t.report_time) <> ''
)
SELECT
  b.fault_handler AS `故障处理人员`,
  COUNT(1) AS `设备故障数`
FROM base_filtered b
WHERE b.fault_handler IS NOT NULL
  AND TRIM(b.fault_handler) <> ''
GROUP BY
  b.fault_handler
ORDER BY
  `设备故障数` ASC,
  `故障处理人员` ASC;


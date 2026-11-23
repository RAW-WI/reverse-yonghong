-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/线外检测管理/设备自主维修/各检测室报修量统计
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: 8e6d6f9b-52f8-4263-8ecc-18be84708a49
-- params: end_data, equipment_code, fault_handler, lab_name, send_date, 保修日期1, 保修日期2, 所属车间, 故障处理人, 设备名称
-- tables: ads_maf_xdl.ads_qos_nefv_jdy_fault_repair_report_d_full

WITH base_filtered AS (
  SELECT
    t.lab_name,
    t.report_time,
    t.fault_handler,
    t.equipment_code
  FROM ads_maf_xdl.ads_qos_nefv_jdy_fault_repair_report_d_full t
  WHERE t.ds = '99991231'
    AND t.report_time IS NOT NULL
    AND TRIM(t.report_time) <> ''
)
SELECT
  b.lab_name AS `检测室`,
  COUNT(1) AS `设备故障数`
FROM base_filtered b
WHERE b.lab_name IS NOT NULL
  AND TRIM(b.lab_name) <> ''
GROUP BY
  b.lab_name
ORDER BY
  `设备故障数` ASC,
  `检测室` ASC;

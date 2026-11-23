-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/线外检测管理/设备自主维修/设备故障明细总览
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: e2441a82-bf6a-431c-9ae2-5dc1ec4affcd
-- params: 
-- tables: ads_maf_xdl.ads_qos_nefv_jdy_fault_repair_report_d_full

-- 设备自主维修-图表1：设备故障明细总览
-- 口径：默认展示全部故障记录，可按所属车间、报修日期、故障处理人、设备名称联动筛选
WITH base_filtered AS (
  SELECT
    t.lab_name,
    t.report_time,
    t.reporter_name,
    t.equipment_type,
    t.fault_phenomenon,
    t.fault_handler,
    t.is_outsource,
    t.flowstate,
    t.repair_content
  FROM ads_maf_xdl.ads_qos_nefv_jdy_fault_repair_report_d_full t
  WHERE  t.report_time IS NOT NULL
    AND TRIM(t.report_time) <> ''
)
SELECT
  b.lab_name AS `所属车间`,
DATE_FORMAT(b.report_time, '%Y年%m月%d日') AS `报修日期`,
  b.reporter_name AS `报修人姓名`,
  b.equipment_type AS `设备名称`,
  b.fault_phenomenon AS `故障现象`,
  b.fault_handler AS `故障处理人`,
      b.is_outsource,
  CASE
    WHEN UPPER(TRIM(COALESCE(b.flowstate, ''))) IN ('1') THEN '是'
    ELSE '否'
  END AS `是否解决`,
  b.repair_content AS `维修内容`
FROM base_filtered b
ORDER BY
  b.report_time DESC,
  b.lab_name ASC,
  b.equipment_type ASC;


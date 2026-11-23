-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/线外检测管理/检测任务管理/日期筛选
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: 010b14ab-0886-4463-9807-f0b186e2955d
-- params: 
-- tables: ads_maf_xdl.ads_qos_nefv_inspection_submission_d_full

-- 检测任务管理-查询1：送检日期筛选条件（动态时间）
-- 用途：为送检日期控件提供可选日期列表
SELECT DISTINCT
*,
CAST(t.send_time AS DATE) as date,

    concat(YEAR(t.send_time), '年') AS 年,
concat(MONTH(t.send_time), '月') AS 月,
concat(MONTH(t.send_time), '月',DAY(t.send_time), '日') AS 日,
  SUBSTR(t.send_time, 1, 10) AS send_date
FROM ads_maf_xdl.ads_qos_nefv_inspection_submission_d_full t
WHERE t.ds = '99991231'
  AND t.send_time IS NOT NULL
  AND TRIM(t.send_time) <> ''
ORDER BY
  send_date DESC;

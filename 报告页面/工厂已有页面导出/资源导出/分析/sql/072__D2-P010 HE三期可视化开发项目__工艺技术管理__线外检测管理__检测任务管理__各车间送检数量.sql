-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/线外检测管理/检测任务管理/各车间送检数量
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: dadc1ddb-eab1-44b0-a927-49894b11316d
-- params: 送检日期年, 送检日期开始日, 送检日期月, 送检日期结束日
-- tables: ads_maf_xdl.ads_qos_nefv_inspection_submission_d_full

WITH base_filtered AS (
  SELECT
    t.department,
    t.send_time
  FROM ads_maf_xdl.ads_qos_nefv_inspection_submission_d_full t
  WHERE t.ds = '99991231'
    AND t.send_time IS NOT NULL
    AND TRIM(t.send_time) <> ''
    <送检日期年>
      AND concat(YEAR(t.send_time), '年') = ?{送检日期年}
    </送检日期年>
    <送检日期月>
      AND concat(MONTH(t.send_time), '月') = ?{送检日期月}
    </送检日期月>
    <送检日期开始日>
      AND SUBSTR(t.send_time, 1, 10) >= date_format(?{送检日期开始日}, 'yyyy-MM-dd')
    </送检日期开始日>
    <送检日期结束日>
      AND SUBSTR(t.send_time, 1, 10) <= date_format(?{送检日期结束日}, 'yyyy-MM-dd')
    </送检日期结束日>
)
SELECT
  b.department AS workshop_name,
  COUNT(1) AS submission_count
FROM base_filtered b
WHERE b.department IS NOT NULL
  AND TRIM(b.department) <> ''
GROUP BY
  b.department
ORDER BY
  submission_count ASC,
  workshop_name ASC;

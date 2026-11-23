-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/线外检测管理/检测任务管理/各检测人员已检量统计
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: 9baa9010-72ba-449a-8802-423498fe979d
-- params: 送检日期年, 送检日期开始日, 送检日期月, 送检日期结束日
-- tables: ads_maf_xdl.ads_qos_nefv_inspection_submission_d_full

  -- 检测任务管理-查询4：各检测人员检测数量统计（升序）
-- 用途：柱状图「各检测人员已检量统计」，用于工作量/绩效分析
-- 修改说明：按 年/月/开始日/结束日 四个参数过滤送检日期
WITH base_filtered AS (
  SELECT
    t.inspector,
    t.is_inspected,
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
  b.inspector,
  COUNT(1) AS inspected_count
FROM base_filtered b
WHERE b.inspector IS NOT NULL
  AND TRIM(b.inspector) <> ''
  AND UPPER(TRIM(COALESCE(b.is_inspected, ''))) IN ('是')
GROUP BY
  b.inspector
ORDER BY
  inspected_count ASC,
  b.inspector ASC;

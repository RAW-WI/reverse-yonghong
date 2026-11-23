-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/线外检测管理/检测任务管理/送检登记明细表
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: 82f4609b-fd3d-4399-b30c-273ea4ad9733
-- params: 送检日期年, 送检日期开始日, 送检日期月, 送检日期结束日
-- tables: ads_maf_xdl.ads_qos_nefv_inspection_submission_d_full

  -- 检测任务管理-查询6：送检登记明细表
-- 用途：默认展示全部已登记信息；按送检日期、检测室名称、产品名称、机型动态筛选
-- 修改说明：按 送检日期年/月/开始日/结束日 四个参数过滤送检日期
WITH base_filtered AS (
  SELECT
    t.department,
    t.send_time,
    t.sender_name,
    t.lab_name,
    t.product_name,
    t.machine_type,
    t.inspection_content,
    t.product_code,
    t.is_urgent,
    t.is_inspected,
    t.inspector,
    t.serial_no,
    t.op_code,
    t.station_code,
    t.remark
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
  b.department AS `部门`,
  b.send_time AS `送检日期`,
  b.sender_name AS `送检人`,
  b.lab_name AS `检测室名称`,
  b.product_name AS `产品名称`,
  b.machine_type AS `机型`,
  b.inspection_content AS `工序或检测内容`,
  b.product_code AS `产品编号`,
  b.is_urgent AS `是否急件`,
  b.is_inspected AS `是否已检测`,
  b.inspector AS `检测人`,
  b.serial_no AS `序列号`,
  b.op_code AS `工序`,
  b.station_code AS `工位`,
  b.remark AS `备注`
FROM base_filtered b
ORDER BY
  b.send_time DESC,
  b.serial_no ASC;

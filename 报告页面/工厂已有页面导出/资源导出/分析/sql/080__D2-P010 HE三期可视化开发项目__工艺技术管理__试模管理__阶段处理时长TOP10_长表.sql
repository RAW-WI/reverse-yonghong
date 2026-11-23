-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/试模管理/阶段处理时长TOP10_长表
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: cad27c1e-b382-4340-980d-c6bd49fa1a04
-- params: 
-- tables: ads_maf_xdl.ads_qos_mold_test_mold_data_v3_d_full

-- 模具管理-模具管理-试模管理-试模流程各阶段时长（长表版）（MySQL）
-- 用途：柱状图「试模流程各阶段时长」——一行 = 一条流程的一个环节，直接以「环节」为维度出图，
--       无需在 BI 层做列转行。与 01_试模流程各阶段时长.sql（宽表/流程明细）口径完全一致。
-- 口径说明：
-- 1) 数据源固定分区 ds = '99991231'，避免全分区扫描。
-- 2) 环节起止节点映射（已与业务确认）：容积、气道、测功是挂在机加/总装环节下的并行验证环节，
--    不串成一条首尾相接的链，因此七个环节时长之和 != 流程总时长。
--      铸造   = f1  1.铸造车间技术质量室发起试模工作申请          → f4  A3 试模铸造车间试模报告上传、结果确认
--      机加   = f7  机加主管确认是否可机加                        → f12 A8 机加环节试模信息、结果有效性、符合性确认
--      总装   = f13 总装生产主管确认是否可总装                    → f14 A9 试模件装机验证信息、结果反馈
--      容积   = f8  A6 试模件机加信息、结果反馈                   → f9  A7.1 试模件燃烧室、水道容积检测结果反馈
--      气道   = f8  A6 试模件机加信息、结果反馈                   → f10 A7.2 气道流量检测结果反馈
--      测功   = f14 A9 试模件装机验证信息、结果反馈               → f15 A10 试模件性能检测结果反馈
--      下结论 = f17 A11 技术处PD对试模铸件、机加、装机质量状态确认（无值时回退 f12 A8 机加确认）
--               → f18 A12 下试模结论、综合意见
-- 3) 时长单位：小时，保留 2 位小数。起止节点任一为空 → duration_hours 为 NULL（表示该环节未发生），
--    该行仍保留，便于 BI 层按环节分组时维度不缺失；取 AVG 时 NULL 自动不计入。
-- 4) stage_sort 为环节展示顺序（铸造 1 → 下结论 7），图表 x 轴按 stage_sort 排序即可还原原型顺序。
-- 5) f1~f18 在 ADS 表中为 VARCHAR（'yyyy-MM-dd HH:mm:ss'），统一 TRIM 后转 DATETIME，避免源端首尾空白导致解析失败。

WITH base_data AS (
  -- 步骤一：读取流程维度，并将审批节点时间字符串统一解析为 DATETIME。
  SELECT
    t.id,
    t.proc_inst_id,
    t.t1 AS proc_inst_name,       -- 流程实例名称
    t.t2 AS exec_status,          -- 执行情况
    SUBSTR(t.t4, 1, 4) AS apply_year, -- 年度（取申请日期年份）
    t.t4 AS apply_date,           -- 申请日期
    t.t8 AS workshop_name,        -- 车间（申请试模单位）
    t.t5 AS mold_type,            -- 模具类型
    t.t6 AS mold_no,              -- 模具编号
    t.t7 AS machine_model,        -- 机型、产品名称
    t.t9 AS trial_round,          -- 试模轮次
    STR_TO_DATE(TRIM(t.f1), '%Y-%m-%d %H:%i:%s') AS f1_dt,   -- 1.铸造车间技术质量室发起试模工作申请
    STR_TO_DATE(TRIM(t.f4), '%Y-%m-%d %H:%i:%s') AS f4_dt,   -- A3 试模铸造车间试模报告上传、结果确认
    STR_TO_DATE(TRIM(t.f7), '%Y-%m-%d %H:%i:%s') AS f7_dt,   -- 机加主管确认是否可机加
    STR_TO_DATE(TRIM(t.f8), '%Y-%m-%d %H:%i:%s') AS f8_dt,   -- A6 试模件机加信息、结果反馈
    STR_TO_DATE(TRIM(t.f9), '%Y-%m-%d %H:%i:%s') AS f9_dt,   -- A7.1 试模件燃烧室、水道容积检测结果反馈
    STR_TO_DATE(TRIM(t.f10), '%Y-%m-%d %H:%i:%s') AS f10_dt, -- A7.2 气道流量检测结果反馈
    STR_TO_DATE(TRIM(t.f12), '%Y-%m-%d %H:%i:%s') AS f12_dt, -- A8 机加环节试模信息、结果有效性、符合性确认
    STR_TO_DATE(TRIM(t.f13), '%Y-%m-%d %H:%i:%s') AS f13_dt, -- 总装生产主管确认是否可总装
    STR_TO_DATE(TRIM(t.f14), '%Y-%m-%d %H:%i:%s') AS f14_dt, -- A9 试模件装机验证信息、结果反馈
    STR_TO_DATE(TRIM(t.f15), '%Y-%m-%d %H:%i:%s') AS f15_dt, -- A10 试模件性能检测结果反馈
    STR_TO_DATE(TRIM(t.f17), '%Y-%m-%d %H:%i:%s') AS f17_dt, -- A11 技术处PD对试模铸件、试模件机加、装机质量状态确认
    STR_TO_DATE(TRIM(t.f18), '%Y-%m-%d %H:%i:%s') AS f18_dt  -- A12 下试模结论、综合意见
  FROM ads_maf_xdl.ads_qos_mold_test_mold_data_v3_d_full t
  WHERE t.ds = '99991231'
),
stage_duration AS (
  -- 步骤二：逐环节计算处理时长（小时），与 01 宽表口径一致。
  -- TIMESTAMPDIFF 在起止任一为 NULL 时返回 NULL，天然表达"该环节未发生"。
  SELECT
    b.id,
    b.proc_inst_id,
    b.proc_inst_name,
    b.exec_status,
    b.apply_year,
    b.apply_date,
    b.workshop_name,
    b.mold_type,
    b.machine_model,
    b.mold_no,
    b.trial_round,
    -- 铸造环节时长：发起申请 → 试模报告上传、结果确认
    ROUND(TIMESTAMPDIFF(SECOND, b.f1_dt, b.f4_dt) / 3600.0, 2) AS cast_hours,
    -- 机加环节时长：机加主管确认可机加 → A8 机加结果确认
    ROUND(TIMESTAMPDIFF(SECOND, b.f7_dt, b.f12_dt) / 3600.0, 2) AS machining_hours,
    -- 总装环节时长：总装主管确认可总装 → A9 装机验证结果反馈
    ROUND(TIMESTAMPDIFF(SECOND, b.f13_dt, b.f14_dt) / 3600.0, 2) AS assembly_hours,
    -- 容积环节时长：A6 机加结果反馈 → A7.1 燃烧室、水道容积检测结果反馈
    ROUND(TIMESTAMPDIFF(SECOND, b.f8_dt, b.f9_dt) / 3600.0, 2) AS volume_hours,
    -- 气道环节时长：A6 机加结果反馈 → A7.2 气道流量检测结果反馈
    ROUND(TIMESTAMPDIFF(SECOND, b.f8_dt, b.f10_dt) / 3600.0, 2) AS air_flow_hours,
    -- 测功环节时长：A9 装机验证结果反馈 → A10 性能检测结果反馈
    ROUND(TIMESTAMPDIFF(SECOND, b.f14_dt, b.f15_dt) / 3600.0, 2) AS power_test_hours,
    -- 下结论环节时长：A11 质量状态确认（无值时回退 A8 机加确认）→ A12 下试模结论、综合意见
    ROUND(TIMESTAMPDIFF(SECOND, COALESCE(b.f17_dt, b.f12_dt), b.f18_dt) / 3600.0, 2) AS conclusion_hours
  FROM base_data b
),
stage_long AS (
  -- 步骤三：七个环节列转行，一行 = 一条流程的一个环节。
  -- stage_sort 固定环节展示顺序，duration_hours 为该环节处理时长（小时），未发生为 NULL。
  SELECT
    s.id,
    s.proc_inst_id,
    s.proc_inst_name,
    s.exec_status,
    s.apply_year,
    s.apply_date,
    s.workshop_name,
    s.mold_type,
    s.machine_model,
    s.mold_no,
    s.trial_round,
    1 AS stage_sort,
    '铸造' AS stage_name,
    s.cast_hours AS duration_hours
  FROM stage_duration s
  UNION ALL
  SELECT
    s.id,
    s.proc_inst_id,
    s.proc_inst_name,
    s.exec_status,
    s.apply_year,
    s.apply_date,
    s.workshop_name,
    s.mold_type,
    s.machine_model,
    s.mold_no,
    s.trial_round,
    2 AS stage_sort,
    '机加' AS stage_name,
    s.machining_hours AS duration_hours
  FROM stage_duration s
  UNION ALL
  SELECT
    s.id,
    s.proc_inst_id,
    s.proc_inst_name,
    s.exec_status,
    s.apply_year,
    s.apply_date,
    s.workshop_name,
    s.mold_type,
    s.machine_model,
    s.mold_no,
    s.trial_round,
    3 AS stage_sort,
    '总装' AS stage_name,
    s.assembly_hours AS duration_hours
  FROM stage_duration s
  UNION ALL
  SELECT
    s.id,
    s.proc_inst_id,
    s.proc_inst_name,
    s.exec_status,
    s.apply_year,
    s.apply_date,
    s.workshop_name,
    s.mold_type,
    s.machine_model,
    s.mold_no,
    s.trial_round,
    4 AS stage_sort,
    '容积' AS stage_name,
    s.volume_hours AS duration_hours
  FROM stage_duration s
  UNION ALL
  SELECT
    s.id,
    s.proc_inst_id,
    s.proc_inst_name,
    s.exec_status,
    s.apply_year,
    s.apply_date,
    s.workshop_name,
    s.mold_type,
    s.machine_model,
    s.mold_no,
    s.trial_round,
    5 AS stage_sort,
    '气道' AS stage_name,
    s.air_flow_hours AS duration_hours
  FROM stage_duration s
  UNION ALL
  SELECT
    s.id,
    s.proc_inst_id,
    s.proc_inst_name,
    s.exec_status,
    s.apply_year,
    s.apply_date,
    s.workshop_name,
    s.mold_type,
    s.machine_model,
    s.mold_no,
    s.trial_round,
    6 AS stage_sort,
    '测功' AS stage_name,
    s.power_test_hours AS duration_hours
  FROM stage_duration s
  UNION ALL
  SELECT
    s.id,
    s.proc_inst_id,
    s.proc_inst_name,
    s.exec_status,
    s.apply_year,
    s.apply_date,
    s.workshop_name,
    s.mold_type,
    s.machine_model,
    s.mold_no,
    s.trial_round,
    7 AS stage_sort,
    '下结论' AS stage_name,
    s.conclusion_hours AS duration_hours
  FROM stage_duration s
)
-- 步骤四：输出长表明细。BI 层可按 stage_name 分组取 AVG(duration_hours) 出"平均处理时长"，
-- 或按 stage_sort 排序直接展示每个流程各环节时长。
SELECT
  l.id,                -- 主键
  l.proc_inst_id,      -- 流程实例ID
  l.proc_inst_name,    -- 流程实例名称
  l.exec_status,       -- 执行情况
  l.apply_year,        -- 年度（取申请日期年份）
  l.apply_date,        -- 申请日期
  l.workshop_name,     -- 车间（申请试模单位）
  l.mold_type,         -- 模具类型
  l.machine_model,     -- 机型、产品名称
  l.mold_no,           -- 模具编号
  l.trial_round,       -- 试模轮次
  l.stage_sort,        -- 环节展示顺序（铸造 1 → 下结论 7）
  l.stage_name,        -- 环节名称（铸造/机加/总装/容积/气道/测功/下结论）
  l.duration_hours     -- 环节处理时长（小时；该环节未发生为 NULL）
FROM stage_long l
ORDER BY
  l.apply_date DESC,
  l.mold_no ASC,
  l.trial_round ASC,
  l.stage_sort ASC;

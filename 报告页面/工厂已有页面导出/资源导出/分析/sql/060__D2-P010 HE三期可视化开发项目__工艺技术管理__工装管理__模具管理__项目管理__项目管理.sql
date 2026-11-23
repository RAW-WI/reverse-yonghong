-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/模具管理/项目管理/项目管理
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: d385e524-2a47-4c8c-b7e2-a03a07b30465
-- params: 年份, 类型
-- tables: YONGHONG.QOS_FIXED_ASSET_PROJECT

-- 工艺管理中心-工装管理-模具管理-项目管理（Oracle，永洪BI）
-- 功能：按类型、年份过滤重算状态后的明细，按项目计划采购定点日期降序成组排序并生成展示序号 no。
-- 除 PROGRESS_EVALUATION 和展示序号 no 外，其余输出字段（含原表 id）的值及字段顺序保持不变。
-- 项目明细配对键：固定资产号 + 项目名称 + 合同号 + 明细序号 + 报告年度。
-- 注意：QOS_FIXED_ASSET_PROJECT 表结构中无 ds 分区字段，因此本 Oracle 查询不添加 ds 条件。

WITH source_data AS (
  -- 步骤一：显式读取所有原始字段，不改变字段顺序。
  SELECT
    t.id,
    t.fixed_asset_no,
    t.project_name,
    t.unit,
    t.quantity,
    t.manufacturer,
    t.key_link,
    t.content,
    t.plan_node,
    t.promote_project,
    t.post_management,
    t.progress_tracking,
    t.apply_date,
    t.tech_requirement_date,
    t.procurement_date,
    t.contract_date,
    t.scheme_review_date,
    t.mold_factory_date,
    t.trial_mold_date,
    t.pre_acceptance_date,
    t.final_acceptance_date,
    t.warranty_expiry_date,
    t.progress_evaluation,
    t.budget_including_tax,
    t.contract_no,
    t.contract_amount_excluding_tax,
    t.contract_amount_including_tax,
    t.designation_date,
    t.create_by,
    t.update_by,
    t.create_time,
    t.update_time,
    t.report_year,
    t.no
  FROM YONGHONG.QOS_FIXED_ASSET_PROJECT t
),
paired_nodes AS (
  -- 步骤二：在同一项目明细内将“计划”与“实际”节点日期配对。
  -- 不仅按固定资产号分组，避免不同项目或合同的节点串行。
  SELECT
    s.id,
    s.fixed_asset_no,
    s.project_name,
    s.unit,
    s.quantity,
    s.manufacturer,
    s.key_link,
    s.content,
    s.plan_node,
    s.promote_project,
    s.post_management,
    s.progress_tracking,
    s.apply_date,
    s.tech_requirement_date,
    s.procurement_date,
    s.contract_date,
    s.scheme_review_date,
    s.mold_factory_date,
    s.trial_mold_date,
    s.pre_acceptance_date,
    s.final_acceptance_date,
    s.warranty_expiry_date,
    s.progress_evaluation,
    s.budget_including_tax,
    s.contract_no,
    s.contract_amount_excluding_tax,
    s.contract_amount_including_tax,
    s.designation_date,
    s.create_by,
    s.update_by,
    s.create_time,
    s.update_time,
    s.report_year,
    s.no,

    MAX(CASE WHEN TRIM(s.key_link) = '计划' THEN s.designation_date END)
      OVER (PARTITION BY s.fixed_asset_no, s.project_name, s.contract_no, s.no, s.report_year) AS plan_designation_date,
    MAX(CASE WHEN TRIM(s.key_link) = '计划' THEN s.procurement_date END)
      OVER (PARTITION BY s.fixed_asset_no, s.project_name, s.contract_no, s.no, s.report_year) AS plan_procurement_date,
    MAX(CASE WHEN TRIM(s.key_link) = '计划' THEN s.scheme_review_date END)
      OVER (PARTITION BY s.fixed_asset_no, s.project_name, s.contract_no, s.no, s.report_year) AS plan_scheme_review_date,
    MAX(CASE WHEN TRIM(s.key_link) = '计划' THEN s.contract_date END)
      OVER (PARTITION BY s.fixed_asset_no, s.project_name, s.contract_no, s.no, s.report_year) AS plan_contract_date,
    MAX(CASE WHEN TRIM(s.key_link) = '计划' THEN s.tech_requirement_date END)
      OVER (PARTITION BY s.fixed_asset_no, s.project_name, s.contract_no, s.no, s.report_year) AS plan_tech_requirement_date,
    MAX(CASE WHEN TRIM(s.key_link) = '计划' THEN s.apply_date END)
      OVER (PARTITION BY s.fixed_asset_no, s.project_name, s.contract_no, s.no, s.report_year) AS plan_apply_date,
    MAX(CASE WHEN TRIM(s.key_link) = '计划' THEN s.mold_factory_date END)
      OVER (PARTITION BY s.fixed_asset_no, s.project_name, s.contract_no, s.no, s.report_year) AS plan_mold_factory_date,
    MAX(CASE WHEN TRIM(s.key_link) = '计划' THEN s.trial_mold_date END)
      OVER (PARTITION BY s.fixed_asset_no, s.project_name, s.contract_no, s.no, s.report_year) AS plan_trial_mold_date,
    MAX(CASE WHEN TRIM(s.key_link) = '计划' THEN s.pre_acceptance_date END)
      OVER (PARTITION BY s.fixed_asset_no, s.project_name, s.contract_no, s.no, s.report_year) AS plan_pre_acceptance_date,
    MAX(CASE WHEN TRIM(s.key_link) = '计划' THEN s.warranty_expiry_date END)
      OVER (PARTITION BY s.fixed_asset_no, s.project_name, s.contract_no, s.no, s.report_year) AS plan_warranty_expiry_date,
    MAX(CASE WHEN TRIM(s.key_link) = '计划' THEN s.final_acceptance_date END)
      OVER (PARTITION BY s.fixed_asset_no, s.project_name, s.contract_no, s.no, s.report_year) AS plan_final_acceptance_date,

    MAX(CASE WHEN TRIM(s.key_link) = '实际' THEN s.designation_date END)
      OVER (PARTITION BY s.fixed_asset_no, s.project_name, s.contract_no, s.no, s.report_year) AS actual_designation_date,
    MAX(CASE WHEN TRIM(s.key_link) = '实际' THEN s.procurement_date END)
      OVER (PARTITION BY s.fixed_asset_no, s.project_name, s.contract_no, s.no, s.report_year) AS actual_procurement_date,
    MAX(CASE WHEN TRIM(s.key_link) = '实际' THEN s.scheme_review_date END)
      OVER (PARTITION BY s.fixed_asset_no, s.project_name, s.contract_no, s.no, s.report_year) AS actual_scheme_review_date,
    MAX(CASE WHEN TRIM(s.key_link) = '实际' THEN s.contract_date END)
      OVER (PARTITION BY s.fixed_asset_no, s.project_name, s.contract_no, s.no, s.report_year) AS actual_contract_date,
    MAX(CASE WHEN TRIM(s.key_link) = '实际' THEN s.tech_requirement_date END)
      OVER (PARTITION BY s.fixed_asset_no, s.project_name, s.contract_no, s.no, s.report_year) AS actual_tech_requirement_date,
    MAX(CASE WHEN TRIM(s.key_link) = '实际' THEN s.apply_date END)
      OVER (PARTITION BY s.fixed_asset_no, s.project_name, s.contract_no, s.no, s.report_year) AS actual_apply_date,
    MAX(CASE WHEN TRIM(s.key_link) = '实际' THEN s.mold_factory_date END)
      OVER (PARTITION BY s.fixed_asset_no, s.project_name, s.contract_no, s.no, s.report_year) AS actual_mold_factory_date,
    MAX(CASE WHEN TRIM(s.key_link) = '实际' THEN s.trial_mold_date END)
      OVER (PARTITION BY s.fixed_asset_no, s.project_name, s.contract_no, s.no, s.report_year) AS actual_trial_mold_date,
    MAX(CASE WHEN TRIM(s.key_link) = '实际' THEN s.pre_acceptance_date END)
      OVER (PARTITION BY s.fixed_asset_no, s.project_name, s.contract_no, s.no, s.report_year) AS actual_pre_acceptance_date,
    MAX(CASE WHEN TRIM(s.key_link) = '实际' THEN s.warranty_expiry_date END)
      OVER (PARTITION BY s.fixed_asset_no, s.project_name, s.contract_no, s.no, s.report_year) AS actual_warranty_expiry_date,
    MAX(CASE WHEN TRIM(s.key_link) = '实际' THEN s.final_acceptance_date END)
      OVER (PARTITION BY s.fixed_asset_no, s.project_name, s.contract_no, s.no, s.report_year) AS actual_final_acceptance_date,

    -- 同一明细的原库中只要存在 C，当全部实际节点已完成时保留 C。
    MAX(CASE WHEN UPPER(TRIM(s.progress_evaluation)) = 'C' THEN 1 ELSE 0 END)
      OVER (PARTITION BY s.fixed_asset_no, s.project_name, s.contract_no, s.no, s.report_year) AS source_c_flag
  FROM source_data s
),
evaluated_data AS (
  -- 步骤三：按 C > G > Y > B 的业务优先级计算项目明细状态。
  -- 进度判断以“实际日期最后到达的阶段”为准，已跨过的中间空节点不再参与判断。
  SELECT
    p.id,
    p.fixed_asset_no,
    p.project_name,
    p.unit,
    p.quantity,
    p.manufacturer,
    p.key_link,
    p.content,
    p.plan_node,
    p.promote_project,
    p.post_management,
    p.progress_tracking,
    p.apply_date,
    p.tech_requirement_date,
    p.procurement_date,
    p.contract_date,
    p.scheme_review_date,
    p.mold_factory_date,
    p.trial_mold_date,
    p.pre_acceptance_date,
    p.final_acceptance_date,
    p.warranty_expiry_date,
    CASE
      -- C 场景一：计划和实际的全部节点日期均为空，项目不启动。
      WHEN p.plan_designation_date IS NULL
       AND p.plan_procurement_date IS NULL
       AND p.plan_scheme_review_date IS NULL
       AND p.plan_contract_date IS NULL
       AND p.plan_tech_requirement_date IS NULL
       AND p.plan_apply_date IS NULL
       AND p.plan_mold_factory_date IS NULL
       AND p.plan_trial_mold_date IS NULL
       AND p.plan_pre_acceptance_date IS NULL
       AND p.plan_warranty_expiry_date IS NULL
       AND p.plan_final_acceptance_date IS NULL
       AND p.actual_designation_date IS NULL
       AND p.actual_procurement_date IS NULL
       AND p.actual_scheme_review_date IS NULL
       AND p.actual_contract_date IS NULL
       AND p.actual_tech_requirement_date IS NULL
       AND p.actual_apply_date IS NULL
       AND p.actual_mold_factory_date IS NULL
       AND p.actual_trial_mold_date IS NULL
       AND p.actual_pre_acceptance_date IS NULL
       AND p.actual_warranty_expiry_date IS NULL
       AND p.actual_final_acceptance_date IS NULL
      THEN 'C'

      -- C 场景二：全部实际节点已完成，但原库中实际保存了 C，则保留 C。
      WHEN p.actual_designation_date IS NOT NULL
       AND p.actual_procurement_date IS NOT NULL
       AND p.actual_scheme_review_date IS NOT NULL
       AND p.actual_contract_date IS NOT NULL
       AND p.actual_tech_requirement_date IS NOT NULL
       AND p.actual_apply_date IS NOT NULL
       AND p.actual_mold_factory_date IS NOT NULL
       AND p.actual_trial_mold_date IS NOT NULL
       AND p.actual_pre_acceptance_date IS NOT NULL
       AND p.actual_warranty_expiry_date IS NOT NULL
       AND p.actual_final_acceptance_date IS NOT NULL
       AND p.source_c_flag = 1
      THEN 'C'

      -- G：终验收是最后一个节点，只要终验收实际日期存在，项目即关闭。
      WHEN p.actual_final_acceptance_date IS NOT NULL
      THEN 'G'

      -- Y：最后到达阶段的实际日期晚于该阶段计划日期。
      WHEN last_actual.plan_date IS NOT NULL
       AND TRUNC(last_actual.actual_date) > TRUNC(last_actual.plan_date)
      THEN 'Y'

      -- Y：最后到达阶段之后的下一个有计划节点已逾期但尚未完成。
      WHEN next_plan.plan_date IS NOT NULL
       AND TRUNC(SYSDATE) > TRUNC(next_plan.plan_date)
      THEN 'Y'

      -- B：最后到达阶段未延期，且其后下一个计划节点尚未逾期。
      ELSE 'B'
    END AS progress_evaluation,
    p.budget_including_tax,
    p.contract_no,
    p.contract_amount_excluding_tax,
    p.contract_amount_including_tax,
    p.designation_date,
    p.create_by,
    p.update_by,
    p.create_time,
    p.update_time,
    p.report_year,
    p.no,
    -- 同一项目明细共用计划采购定点日期排序，避免计划/实际日期不同导致两行分散。
    p.plan_designation_date AS project_designation_date
  FROM paired_nodes p
  OUTER APPLY (
    -- 按业务推进顺序倒序取最后一个已有实际日期的阶段。
    SELECT
      n.node_seq,
      n.plan_date,
      n.actual_date
    FROM (
      SELECT 1 AS node_seq, p.plan_designation_date AS plan_date, p.actual_designation_date AS actual_date FROM dual
      UNION ALL
      SELECT 2, p.plan_procurement_date, p.actual_procurement_date FROM dual
      UNION ALL
      SELECT 3, p.plan_scheme_review_date, p.actual_scheme_review_date FROM dual
      UNION ALL
      SELECT 4, p.plan_contract_date, p.actual_contract_date FROM dual
      UNION ALL
      SELECT 5, p.plan_tech_requirement_date, p.actual_tech_requirement_date FROM dual
      UNION ALL
      SELECT 6, p.plan_apply_date, p.actual_apply_date FROM dual
      UNION ALL
      SELECT 7, p.plan_mold_factory_date, p.actual_mold_factory_date FROM dual
      UNION ALL
      SELECT 8, p.plan_trial_mold_date, p.actual_trial_mold_date FROM dual
      UNION ALL
      SELECT 9, p.plan_pre_acceptance_date, p.actual_pre_acceptance_date FROM dual
      UNION ALL
      SELECT 10, p.plan_warranty_expiry_date, p.actual_warranty_expiry_date FROM dual
      UNION ALL
      SELECT 11, p.plan_final_acceptance_date, p.actual_final_acceptance_date FROM dual
    ) n
    WHERE n.actual_date IS NOT NULL
    ORDER BY n.node_seq DESC
    FETCH FIRST 1 ROW ONLY
  ) last_actual
  OUTER APPLY (
    -- 从最后到达阶段之后，正序取下一个有计划日期的未完成阶段。
    SELECT
      n.node_seq,
      n.plan_date
    FROM (
      SELECT 1 AS node_seq, p.plan_designation_date AS plan_date, p.actual_designation_date AS actual_date FROM dual
      UNION ALL
      SELECT 2, p.plan_procurement_date, p.actual_procurement_date FROM dual
      UNION ALL
      SELECT 3, p.plan_scheme_review_date, p.actual_scheme_review_date FROM dual
      UNION ALL
      SELECT 4, p.plan_contract_date, p.actual_contract_date FROM dual
      UNION ALL
      SELECT 5, p.plan_tech_requirement_date, p.actual_tech_requirement_date FROM dual
      UNION ALL
      SELECT 6, p.plan_apply_date, p.actual_apply_date FROM dual
      UNION ALL
      SELECT 7, p.plan_mold_factory_date, p.actual_mold_factory_date FROM dual
      UNION ALL
      SELECT 8, p.plan_trial_mold_date, p.actual_trial_mold_date FROM dual
      UNION ALL
      SELECT 9, p.plan_pre_acceptance_date, p.actual_pre_acceptance_date FROM dual
      UNION ALL
      SELECT 10, p.plan_warranty_expiry_date, p.actual_warranty_expiry_date FROM dual
      UNION ALL
      SELECT 11, p.plan_final_acceptance_date, p.actual_final_acceptance_date FROM dual
    ) n
    WHERE n.node_seq > NVL(last_actual.node_seq, 0)
      AND n.plan_date IS NOT NULL
      AND n.actual_date IS NULL
    ORDER BY n.node_seq
    FETCH FIRST 1 ROW ONLY
  ) next_plan
)
-- 步骤四：先按类型、年份过滤，再生成项目组展示序号 no，保留原表 id。
-- DENSE_RANK 仅对本层 WHERE 过滤后的项目编号，从 1 开始；原始 e.no 仍用于项目明细配对和区分。
-- 日期为空的项目排在最后；日期相同时按完整明细键排序，同一明细先计划、后实际。
SELECT
  e.id AS id, -- 原表序号
  e.fixed_asset_no AS fixed_asset_no, -- 固定资产号
  e.project_name AS project_name, -- 项目名称
  e.unit AS unit, -- 单位
  e.quantity AS quantity, -- 数量
  e.manufacturer AS manufacturer, -- 制造商
  e.key_link AS key_link, -- 重点环节（计划/实际）
  e.content AS content, -- 内容
  e.plan_node AS plan_node, -- 计划节点
  e.promote_project AS promote_project, -- 推进
  e.post_management AS post_management, -- 项目后管理
  e.progress_tracking AS progress_tracking, -- 进度跟踪
  e.apply_date AS apply_date, -- 立项申请日期
  e.tech_requirement_date AS tech_requirement_date, -- 技术需求日期
  e.procurement_date AS procurement_date, -- 采购流程日期
  e.contract_date AS contract_date, -- 合同签订日期
  e.scheme_review_date AS scheme_review_date, -- 方案会审日期
  e.mold_factory_date AS mold_factory_date, -- 模具回厂日期
  e.trial_mold_date AS trial_mold_date, -- 试模完成/报量日期
  e.pre_acceptance_date AS pre_acceptance_date, -- 预验收日期
  e.final_acceptance_date AS final_acceptance_date, -- 终验收日期
  e.warranty_expiry_date AS warranty_expiry_date, -- 质保到期日期
  e.progress_evaluation AS progress_evaluation, -- 进度评估：G/B/Y/C
  e.budget_including_tax AS budget_including_tax, -- 预算（含税）
  e.contract_no AS contract_no, -- 合同号
  e.contract_amount_excluding_tax AS contract_amount_excluding_tax, -- 合同金额（不含税）
  e.contract_amount_including_tax AS contract_amount_including_tax, -- 合同金额（含税）
  e.designation_date AS designation_date, -- 采购定点日期
  e.create_by AS create_by, -- 创建人
  e.update_by AS update_by, -- 更新人
  e.create_time AS create_time, -- 创建时间
  e.update_time AS update_time, -- 更新时间
  e.report_year AS report_year, -- 报告年度
  DENSE_RANK() OVER (
    ORDER BY e.project_designation_date DESC NULLS LAST,
             e.fixed_asset_no, e.project_name, e.contract_no, e.no, e.report_year
  ) AS no -- 项目组展示序号：同一明细计划/实际共用编号，过滤后输出 1、1、2、2……
FROM evaluated_data e
WHERE 1 = 1
<类型>
  AND (e.progress_evaluation = CASE ?{类型}
      WHEN '关闭' THEN 'G'
      WHEN '延期' THEN 'Y'
      WHEN '正常展开' THEN 'B'
      WHEN '不启动' THEN 'C'
    END
  )
</类型>
<年份>
  AND (e.report_year = ?{年份})
</年份>
-- 按输出展示序号 no 升序（不是原始 e.no），组内先计划、后实际，原表 ID 用于同类型行的稳定排序。
-- key_link 为 NVARCHAR2，简单 CASE 的比较常量需使用相同的国家字符集。
ORDER BY no ASC,
         CASE TRIM(e.key_link) WHEN N'计划' THEN 1 WHEN N'实际' THEN 2 ELSE 3 END,
         e.id;

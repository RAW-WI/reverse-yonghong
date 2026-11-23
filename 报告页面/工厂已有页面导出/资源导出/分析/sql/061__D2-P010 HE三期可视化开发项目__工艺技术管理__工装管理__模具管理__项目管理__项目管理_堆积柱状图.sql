-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/模具管理/项目管理/项目管理_堆积柱状图
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: 69513e4c-b563-4542-9ef7-6c1d0e1d6de2
-- params: 
-- tables: YONGHONG.QOS_FIXED_ASSET_PROJECT

-- 工艺管理中心-工装管理-模具管理-项目管理进度汇总（Oracle，永洪BI）
-- 数据源口径：
-- 1. 状态判断逻辑与“项目管理详情列表”完全一致；
-- 2. 仅校验至“试模完成/报量”；
-- 3. 预验收、终验收、质保到期仅原样保留，不参与 PROGRESS_EVALUATION 计算；
-- 4. 项目明细配对键：
--    固定资产号 + 项目名称 + 合同号 + 明细序号 + 报告年度。

WITH source_data AS (
    -- 步骤一：读取原始字段。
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
    -- 步骤二：
    -- 在同一项目明细内将“计划”和“实际”日期进行配对。
    -- 状态判断仅取“采购定点 -> 试模完成/报量”范围内的 8 个节点。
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

        /* =========================
           计划日期：仅前 8 个节点
           ========================= */

        MAX(
            CASE
                WHEN TRIM(s.key_link) = '计划'
                THEN s.designation_date
            END
        ) OVER (
            PARTITION BY
                s.fixed_asset_no,
                s.project_name,
                s.contract_no,
                s.no,
                s.report_year
        ) AS plan_designation_date,

        MAX(
            CASE
                WHEN TRIM(s.key_link) = '计划'
                THEN s.procurement_date
            END
        ) OVER (
            PARTITION BY
                s.fixed_asset_no,
                s.project_name,
                s.contract_no,
                s.no,
                s.report_year
        ) AS plan_procurement_date,

        MAX(
            CASE
                WHEN TRIM(s.key_link) = '计划'
                THEN s.scheme_review_date
            END
        ) OVER (
            PARTITION BY
                s.fixed_asset_no,
                s.project_name,
                s.contract_no,
                s.no,
                s.report_year
        ) AS plan_scheme_review_date,

        MAX(
            CASE
                WHEN TRIM(s.key_link) = '计划'
                THEN s.contract_date
            END
        ) OVER (
            PARTITION BY
                s.fixed_asset_no,
                s.project_name,
                s.contract_no,
                s.no,
                s.report_year
        ) AS plan_contract_date,

        MAX(
            CASE
                WHEN TRIM(s.key_link) = '计划'
                THEN s.tech_requirement_date
            END
        ) OVER (
            PARTITION BY
                s.fixed_asset_no,
                s.project_name,
                s.contract_no,
                s.no,
                s.report_year
        ) AS plan_tech_requirement_date,

        MAX(
            CASE
                WHEN TRIM(s.key_link) = '计划'
                THEN s.apply_date
            END
        ) OVER (
            PARTITION BY
                s.fixed_asset_no,
                s.project_name,
                s.contract_no,
                s.no,
                s.report_year
        ) AS plan_apply_date,

        MAX(
            CASE
                WHEN TRIM(s.key_link) = '计划'
                THEN s.mold_factory_date
            END
        ) OVER (
            PARTITION BY
                s.fixed_asset_no,
                s.project_name,
                s.contract_no,
                s.no,
                s.report_year
        ) AS plan_mold_factory_date,

        MAX(
            CASE
                WHEN TRIM(s.key_link) = '计划'
                THEN s.trial_mold_date
            END
        ) OVER (
            PARTITION BY
                s.fixed_asset_no,
                s.project_name,
                s.contract_no,
                s.no,
                s.report_year
        ) AS plan_trial_mold_date,

        /* =========================
           实际日期：仅前 8 个节点
           ========================= */

        MAX(
            CASE
                WHEN TRIM(s.key_link) = '实际'
                THEN s.designation_date
            END
        ) OVER (
            PARTITION BY
                s.fixed_asset_no,
                s.project_name,
                s.contract_no,
                s.no,
                s.report_year
        ) AS actual_designation_date,

        MAX(
            CASE
                WHEN TRIM(s.key_link) = '实际'
                THEN s.procurement_date
            END
        ) OVER (
            PARTITION BY
                s.fixed_asset_no,
                s.project_name,
                s.contract_no,
                s.no,
                s.report_year
        ) AS actual_procurement_date,

        MAX(
            CASE
                WHEN TRIM(s.key_link) = '实际'
                THEN s.scheme_review_date
            END
        ) OVER (
            PARTITION BY
                s.fixed_asset_no,
                s.project_name,
                s.contract_no,
                s.no,
                s.report_year
        ) AS actual_scheme_review_date,

        MAX(
            CASE
                WHEN TRIM(s.key_link) = '实际'
                THEN s.contract_date
            END
        ) OVER (
            PARTITION BY
                s.fixed_asset_no,
                s.project_name,
                s.contract_no,
                s.no,
                s.report_year
        ) AS actual_contract_date,

        MAX(
            CASE
                WHEN TRIM(s.key_link) = '实际'
                THEN s.tech_requirement_date
            END
        ) OVER (
            PARTITION BY
                s.fixed_asset_no,
                s.project_name,
                s.contract_no,
                s.no,
                s.report_year
        ) AS actual_tech_requirement_date,

        MAX(
            CASE
                WHEN TRIM(s.key_link) = '实际'
                THEN s.apply_date
            END
        ) OVER (
            PARTITION BY
                s.fixed_asset_no,
                s.project_name,
                s.contract_no,
                s.no,
                s.report_year
        ) AS actual_apply_date,

        MAX(
            CASE
                WHEN TRIM(s.key_link) = '实际'
                THEN s.mold_factory_date
            END
        ) OVER (
            PARTITION BY
                s.fixed_asset_no,
                s.project_name,
                s.contract_no,
                s.no,
                s.report_year
        ) AS actual_mold_factory_date,

        MAX(
            CASE
                WHEN TRIM(s.key_link) = '实际'
                THEN s.trial_mold_date
            END
        ) OVER (
            PARTITION BY
                s.fixed_asset_no,
                s.project_name,
                s.contract_no,
                s.no,
                s.report_year
        ) AS actual_trial_mold_date,

        -- 与详情列表一致：
        -- 同一明细原库只要存在 C，
        -- 当前 8 个实际节点全部完成时保留 C。
        MAX(
            CASE
                WHEN UPPER(TRIM(s.progress_evaluation)) = 'C'
                THEN 1
                ELSE 0
            END
        ) OVER (
            PARTITION BY
                s.fixed_asset_no,
                s.project_name,
                s.contract_no,
                s.no,
                s.report_year
        ) AS source_c_flag

    FROM source_data s
),

evaluated_data AS (
    -- 步骤三：
    -- 完全按照详情列表的 C > G > Y > B 优先级重新计算状态。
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

            /* =========================================
               C 场景一：项目不启动
               前 8 个计划节点 + 前 8 个实际节点全为空
               ========================================= */
            WHEN p.plan_designation_date IS NULL
             AND p.plan_procurement_date IS NULL
             AND p.plan_scheme_review_date IS NULL
             AND p.plan_contract_date IS NULL
             AND p.plan_tech_requirement_date IS NULL
             AND p.plan_apply_date IS NULL
             AND p.plan_mold_factory_date IS NULL
             AND p.plan_trial_mold_date IS NULL

             AND p.actual_designation_date IS NULL
             AND p.actual_procurement_date IS NULL
             AND p.actual_scheme_review_date IS NULL
             AND p.actual_contract_date IS NULL
             AND p.actual_tech_requirement_date IS NULL
             AND p.actual_apply_date IS NULL
             AND p.actual_mold_factory_date IS NULL
             AND p.actual_trial_mold_date IS NULL
            THEN 'C'

            /* =========================================
               C 场景二：
               前 8 个实际节点全部完成，
               且原库该明细存在 C，则保留 C
               ========================================= */
            WHEN p.actual_designation_date IS NOT NULL
             AND p.actual_procurement_date IS NOT NULL
             AND p.actual_scheme_review_date IS NOT NULL
             AND p.actual_contract_date IS NOT NULL
             AND p.actual_tech_requirement_date IS NOT NULL
             AND p.actual_apply_date IS NOT NULL
             AND p.actual_mold_factory_date IS NOT NULL
             AND p.actual_trial_mold_date IS NOT NULL
             AND p.source_c_flag = 1
            THEN 'C'

            /* =========================================
               G：
               状态仅判断至“试模完成/报量”。
               只要试模完成实际日期存在即关闭。
               ========================================= */
            WHEN p.actual_trial_mold_date IS NOT NULL
            THEN 'G'

            /* =========================================
               Y 场景一：
               实际最后到达节点晚于该节点计划日期
               ========================================= */
            WHEN last_actual.plan_date IS NOT NULL
             AND TRUNC(last_actual.actual_date)
                 > TRUNC(last_actual.plan_date)
            THEN 'Y'

            /* =========================================
               Y 场景二：
               最后实际节点之后，
               下一个有计划但未完成节点已经逾期
               ========================================= */
            WHEN next_plan.plan_date IS NOT NULL
             AND TRUNC(SYSDATE) > TRUNC(next_plan.plan_date)
            THEN 'Y'

            /* =========================================
               B：
               当前没有触发 C / G / Y
               ========================================= */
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
        p.no

    FROM paired_nodes p

    OUTER APPLY (
        -- 与详情列表一致：
        -- 仅在“采购定点 -> 试模完成”范围内，
        -- 按业务顺序倒序获取最后一个已有实际日期的节点。
        SELECT
            n.node_seq,
            n.plan_date,
            n.actual_date
        FROM (
            SELECT
                1 AS node_seq,
                p.plan_designation_date AS plan_date,
                p.actual_designation_date AS actual_date
            FROM dual

            UNION ALL

            SELECT
                2,
                p.plan_procurement_date,
                p.actual_procurement_date
            FROM dual

            UNION ALL

            SELECT
                3,
                p.plan_scheme_review_date,
                p.actual_scheme_review_date
            FROM dual

            UNION ALL

            SELECT
                4,
                p.plan_contract_date,
                p.actual_contract_date
            FROM dual

            UNION ALL

            SELECT
                5,
                p.plan_tech_requirement_date,
                p.actual_tech_requirement_date
            FROM dual

            UNION ALL

            SELECT
                6,
                p.plan_apply_date,
                p.actual_apply_date
            FROM dual

            UNION ALL

            SELECT
                7,
                p.plan_mold_factory_date,
                p.actual_mold_factory_date
            FROM dual

            UNION ALL

            SELECT
                8,
                p.plan_trial_mold_date,
                p.actual_trial_mold_date
            FROM dual

        ) n
        WHERE n.actual_date IS NOT NULL
        ORDER BY n.node_seq DESC
        FETCH FIRST 1 ROW ONLY
    ) last_actual

    OUTER APPLY (
        -- 与详情列表一致：
        -- 从最后实际到达节点之后，
        -- 查找下一个“有计划日期但没有实际日期”的节点。
        -- 范围仅到试模完成。
        SELECT
            n.node_seq,
            n.plan_date
        FROM (
            SELECT
                1 AS node_seq,
                p.plan_designation_date AS plan_date,
                p.actual_designation_date AS actual_date
            FROM dual

            UNION ALL

            SELECT
                2,
                p.plan_procurement_date,
                p.actual_procurement_date
            FROM dual

            UNION ALL

            SELECT
                3,
                p.plan_scheme_review_date,
                p.actual_scheme_review_date
            FROM dual

            UNION ALL

            SELECT
                4,
                p.plan_contract_date,
                p.actual_contract_date
            FROM dual

            UNION ALL

            SELECT
                5,
                p.plan_tech_requirement_date,
                p.actual_tech_requirement_date
            FROM dual

            UNION ALL

            SELECT
                6,
                p.plan_apply_date,
                p.actual_apply_date
            FROM dual

            UNION ALL

            SELECT
                7,
                p.plan_mold_factory_date,
                p.actual_mold_factory_date
            FROM dual

            UNION ALL

            SELECT
                8,
                p.plan_trial_mold_date,
                p.actual_trial_mold_date
            FROM dual

        ) n
        WHERE n.node_seq > NVL(last_actual.node_seq, 0)
          AND n.plan_date IS NOT NULL
          AND n.actual_date IS NULL
        ORDER BY n.node_seq
        FETCH FIRST 1 ROW ONLY
    ) next_plan
),

filtered_data AS (
    -- 步骤四：
    -- 取得与详情列表一致的重算后明细数据。
    SELECT
        e.id AS id, -- 序号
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

        -- 以下三个字段仍然输出，
        -- 但不参与状态计算。
        e.pre_acceptance_date AS pre_acceptance_date, -- 预验收日期
        e.final_acceptance_date AS final_acceptance_date, -- 终验收日期
        e.warranty_expiry_date AS warranty_expiry_date, -- 质保到期日期

        e.progress_evaluation AS progress_evaluation, -- 重算进度评估：G/B/Y/C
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
        e.no AS no -- 明细序号
    FROM evaluated_data e
)

-- 步骤五：
-- 基于与详情列表完全一致的 PROGRESS_EVALUATION 做年度汇总。
SELECT
    f.report_year AS "年份",

    CASE TO_CHAR(f.progress_evaluation)
        WHEN 'G' THEN '关闭'
        WHEN 'C' THEN '不启动'
        WHEN 'B' THEN '正常展开'
        WHEN 'Y' THEN '延期'
        ELSE '其他'
    END AS "类型",

    COUNT(1) / 2 AS "项目数",

    ROUND(
        SUM(f.budget_including_tax),
        2
    ) / 2 AS "预算（万元）",

    ROUND(
        SUM(
            CASE
                WHEN REGEXP_LIKE(
                    REPLACE(
                        TRIM(f.contract_amount_including_tax),
                        ',',
                        ''
                    ),
                    '^[+-]?[0-9]+(\.[0-9]+)?$'
                )
                THEN TO_NUMBER(
                    REPLACE(
                        TRIM(f.contract_amount_including_tax),
                        ',',
                        ''
                    )
                )
                ELSE 0
            END
        ),
        2
    ) / 2 AS "合同金额（含税）（万元）"

FROM filtered_data f

WHERE f.report_year IS NOT NULL
  AND TO_CHAR(f.progress_evaluation) IN ('G', 'C', 'B', 'Y')

GROUP BY
    f.report_year,
    TO_CHAR(f.progress_evaluation)

ORDER BY
    f.report_year,
    CASE TO_CHAR(f.progress_evaluation)
        WHEN 'G' THEN '关闭'
        WHEN 'C' THEN '不启动'
        WHEN 'B' THEN '正常展开'
        WHEN 'Y' THEN '延期'
        ELSE '其他'
    END;

-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/产能规划/P计划产能分析/发动机/发动机P计划产能分析_NE
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: b7a358f8-8192-4232-804c-2b887b267d63
-- params: 折扣百分比_NE
-- tables: QOS_BI_FDJ_PPLAN_MONTHLY_DEMAND_INPOT, QOS_BI_FDJ_PPLAN_JPH_DETAIL_INPOT, YONGHONG.QOS_BI_FDJ_PPLAN_JPH_DETAIL_INPOT, QOS_BI_FDJ_PPLAN_JPH_SUMMARY_INPOT

-- =========================================================
-- 图表计算：发动机P计划产能分析（按车间口径重写）
-- 输出字段：年月、车间、指标、指标数值、需求产能
-- 口径说明：
-- 1) 需求产能 = DEMAND_QTY（按产品+年月汇总）
-- 2) 车间JPH = QOS_BI_FDJ_PPLAN_JPH_DETAIL_INPOT 按 workshop 求和
-- 3) 极限产能 = 车间JPH * 日工时 * 排产天数
-- 4) 产能缺口 = GREATEST(需求产能 - 极限产能, 0)
-- =========================================================







WITH cte_demand_month AS (
    -- 步骤1：按产品+年月汇总需求与排产天数
    SELECT
        t.product_name,
        TO_CHAR(t.demand_month, 'YYYY-MM') AS demand_ym,
        SUM(t.demand_qty) AS demand_qty_num,
        MAX(t.schedule_days) AS schedule_days_num
    FROM QOS_BI_FDJ_PPLAN_MONTHLY_DEMAND_INPOT t
    WHERE t.product_name = 'NE'
    GROUP BY
        t.product_name,
        TO_CHAR(t.demand_month, 'YYYY-MM')
),
cte_detail_workshop_jph AS (
    -- 步骤2：按明细表 workshop 汇总JPH（核心口径）
    SELECT
        t.workshop,
        SUM(t.jph) AS workshop_jph_num
    FROM QOS_BI_FDJ_PPLAN_JPH_DETAIL_INPOT t
        WHERE t.product_name = 'NE'
    GROUP BY
        t.workshop
),
cte_summary_workshop_hour AS (
    -- 步骤3：从汇总表提取产品+车间的日工时


SELECT 
--sum(qbfpjdi.JPH) AS JPH
--,
qbfpjdi.WORKSHOP AS  workshop,
qbfpjdi.product_name 
--,'排产' AS CATEGORY
,max(qbfpjdi.DAILY_WORK_HOUR) AS daily_work_hour_num

FROM YONGHONG.QOS_BI_FDJ_PPLAN_JPH_DETAIL_INPOT qbfpjdi 
 WHERE qbfpjdi.product_name = 'NE'
GROUP BY WORKSHOP,PRODUCT_NAME





--    SELECT
--        t.product_name,
--        t.workshop,
--        MAX(t.daily_work_hour) AS daily_work_hour_num
--    FROM QOS_BI_FDJ_PPLAN_JPH_SUMMARY_INPOT t
--        WHERE t.product_name = 'NE'
--    GROUP BY
--        t.product_name,
--        t.workshop
),
cte_month_workshop_capacity AS (
    -- 步骤4：关联需求与车间能力，计算极限产能与需求产能
    SELECT
        d.demand_ym,
        s.workshop,
        d.demand_qty_num 
   <折扣百分比_NE> 
        *
 ?{折扣百分比_NE} 
</折扣百分比_NE>
        AS demand_capacity_num ,
        j.workshop_jph_num * s.daily_work_hour_num * d.schedule_days_num 

        
         AS limit_capacity_num
    FROM cte_demand_month d
    INNER JOIN cte_summary_workshop_hour s
        ON s.product_name = d.product_name
    INNER JOIN cte_detail_workshop_jph j
        ON j.workshop = s.workshop
),
cte_final_union AS (
    -- 步骤5：合并极限产能与产能缺口
    SELECT
        q.demand_ym,
        q.workshop,
        '极限产能' AS metric_name,
        q.limit_capacity_num AS metric_value_num,
        q.demand_capacity_num
    FROM cte_month_workshop_capacity q

    UNION ALL

    SELECT
        q.demand_ym,
        q.workshop,
        '产能缺口' AS metric_name,
        CASE
            WHEN q.demand_capacity_num - q.limit_capacity_num > 0 THEN q.demand_capacity_num - q.limit_capacity_num
            ELSE 0
        END AS metric_value_num,
        q.demand_capacity_num
    FROM cte_month_workshop_capacity q
),
cte_final_metric AS (
    -- 步骤6：收敛最终口径到“年月+车间+指标”
    SELECT
        q.demand_ym,
        q.workshop,
        q.metric_name,
        SUM(q.metric_value_num) AS metric_value_num,
        MAX(q.demand_capacity_num) AS demand_capacity_num
    FROM cte_final_union q
    GROUP BY
        q.demand_ym,
        q.workshop,
        q.metric_name
)
SELECT
    q.demand_ym AS 年月,
    q.workshop AS 车间,
    q.metric_name AS 指标,
    ROUND(q.metric_value_num, 1) AS 指标数值,
    ROUND(q.demand_capacity_num, 1) AS 需求产能
FROM cte_final_metric q
ORDER BY
    q.demand_ym,
    q.workshop,
    CASE WHEN q.metric_name = '产能缺口' THEN 999 ELSE 1 END;

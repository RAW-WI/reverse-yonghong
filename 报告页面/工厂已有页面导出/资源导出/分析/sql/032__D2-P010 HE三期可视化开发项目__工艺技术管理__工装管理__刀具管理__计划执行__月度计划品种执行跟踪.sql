-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/刀具管理/计划执行/月度计划品种执行跟踪
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: f556ca03-287e-42ba-ac60-309d122d0953
-- params: 
-- tables: ads_maf_xdl.ads_qos_daoju_plan_order_execution_monthly_d_full

SELECT
    plan_month,
    plan_count,
    generated_plan_count,
    not_generated_count,
    order_generate_rate,
    order_complete_rate,
    job_name,
    batch_dt,
    ds,
    'completed_count' AS metric_code,
    '订单交付完成单数' AS metric_name,
    COALESCE(completed_count, 0) AS metric_value,
    1 AS metric_sort
FROM ads_maf_xdl.ads_qos_daoju_plan_order_execution_monthly_d_full

UNION ALL

SELECT
    plan_month,
    plan_count,
    generated_plan_count,
    not_generated_count,
    order_generate_rate,
    order_complete_rate,
    job_name,
    batch_dt,
    ds,
    'not_due_incomplete_count' AS metric_code,
    '未到期未完成单数' AS metric_name,
    COALESCE(not_due_incomplete_count, 0) AS metric_value,
    2 AS metric_sort
FROM ads_maf_xdl.ads_qos_daoju_plan_order_execution_monthly_d_full

UNION ALL

SELECT
    plan_month,
    plan_count,
    generated_plan_count,
    not_generated_count,
    order_generate_rate,
    order_complete_rate,
    job_name,
    batch_dt,
    ds,
    'overdue_incomplete_count' AS metric_code,
    '到期未完成单数' AS metric_name,
    COALESCE(overdue_incomplete_count, 0) AS metric_value,
    3 AS metric_sort
FROM ads_maf_xdl.ads_qos_daoju_plan_order_execution_monthly_d_full

ORDER BY plan_month, metric_sort;

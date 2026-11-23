-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/模具管理/固投摊销/壳体模具摊销——合计
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: 72c6cf8a-e1cf-45c3-95ff-ce8cf545b46c
-- params: 
-- tables: YONGHONG.QOS_FINANCIAL_INDICATOR_BREAKDOWN

SELECT 
    '财务指标分解合计' AS indicator_type,
    '壳体' as type,
    SUM(TO_NUMBER(BUDGET_10K)) AS total_value
FROM YONGHONG.QOS_FINANCIAL_INDICATOR_BREAKDOWN
WHERE CATEGORY = '壳体'
  AND TO_CHAR(DATE_TIME, 'YYYY') = TO_CHAR(SYSDATE, 'YYYY')  
UNION ALL
SELECT 
    '实际发生合计' AS indicator_type,
'壳体' as type,
    SUM(TO_NUMBER(ACTUAL_10K)) AS total_value
FROM YONGHONG.QOS_FINANCIAL_INDICATOR_BREAKDOWN
WHERE CATEGORY = '壳体'
  AND TO_CHAR(DATE_TIME, 'YYYY') = TO_CHAR(SYSDATE, 'YYYY');

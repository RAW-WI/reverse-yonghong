-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/模具管理/固投摊销/整机模具摊销——合计
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: e1c4de44-40c0-4574-867f-a36e472ffd42
-- params: 
-- tables: YONGHONG.QOS_FINANCIAL_INDICATOR_BREAKDOWN


  SELECT 
    '财务指标分解合计' AS indicator_type,
    '整机' as type,
    SUM(TO_NUMBER(BUDGET_10K)) AS total_value
FROM YONGHONG.QOS_FINANCIAL_INDICATOR_BREAKDOWN
WHERE CATEGORY = '整机'
  AND TO_CHAR(DATE_TIME, 'YYYY') = TO_CHAR(SYSDATE, 'YYYY')  
UNION ALL
SELECT 
    '实际发生合计' AS indicator_type,
'整机' as type,
    SUM(TO_NUMBER(ACTUAL_10K)) AS total_value
FROM YONGHONG.QOS_FINANCIAL_INDICATOR_BREAKDOWN
WHERE CATEGORY = '整机'
  AND TO_CHAR(DATE_TIME, 'YYYY') = TO_CHAR(SYSDATE, 'YYYY');

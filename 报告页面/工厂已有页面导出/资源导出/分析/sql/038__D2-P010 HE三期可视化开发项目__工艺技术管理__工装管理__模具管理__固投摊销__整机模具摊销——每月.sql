-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/模具管理/固投摊销/整机模具摊销——每月
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: 6110d6c3-aea3-4d5c-a5bc-8a4edd1a6cb7
-- params: 
-- tables: YONGHONG.QOS_FINANCIAL_INDICATOR_BREAKDOWN

SELECT 
    TO_CHAR(DATE_TIME, 'YYYY-MM') AS month, 
    SUM(TO_NUMBER(BUDGET_10K)) AS budget_value,      -- 财务指标分解 
    SUM(TO_NUMBER(ACTUAL_10K)) AS actual_value,      -- 实际发生 
    ROUND(SUM(TO_NUMBER(ACTUAL_10K)) / NULLIF(SUM(TO_NUMBER(BUDGET_10K)) , 0) , 2) AS achievement_rate  -- 达成率(%) 
FROM 
    YONGHONG.QOS_FINANCIAL_INDICATOR_BREAKDOWN 
WHERE 
    CATEGORY = '整机' 
    AND TO_CHAR(DATE_TIME, 'YYYY') = TO_CHAR(SYSDATE, 'YYYY')  
GROUP BY 
    TO_CHAR(DATE_TIME, 'YYYY-MM') 
ORDER BY 
    month  

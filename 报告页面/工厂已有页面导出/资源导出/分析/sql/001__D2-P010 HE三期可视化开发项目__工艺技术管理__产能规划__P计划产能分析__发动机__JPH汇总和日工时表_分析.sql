-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/产能规划/P计划产能分析/发动机/JPH汇总和日工时表_分析
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: 8bc72b16-ffca-4be7-b529-bfb3dbfc6915
-- params: 
-- tables: YONGHONG.QOS_BI_FDJ_PPLAN_JPH_DETAIL_INPOT

SELECT  sum(qbfpjdi.JPH) AS JPH
,qbfpjdi.WORKSHOP,PRODUCT_NAME 
,'排产' AS CATEGORY
,max(qbfpjdi.DAILY_WORK_HOUR) AS DAILY_WORK_HOUR

FROM YONGHONG.QOS_BI_FDJ_PPLAN_JPH_DETAIL_INPOT qbfpjdi  GROUP BY WORKSHOP,PRODUCT_NAME



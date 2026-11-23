-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/产能规划/P计划产能分析/新能源/电池/产线基础信息
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: 3a367e9f-65f7-4f15-a383-a2b7ea657c82
-- params: 
-- tables: YONGHONG.QOS_BI_NEV_ECU_LINE_BASE_INPOT

SELECT 
    ID AS "主键ID",
    LINE_NAME AS "生产线",
    JPH,
    STD_WORK_HOUR_PER_SHIFT AS "标准工时/班",
    DELAY_HOUR_PER_SHIFT AS "延时/班",
    WORK_HOUR_PER_SHIFT AS "工作时间/班",
    START_SHIFT_CNT AS "开动班次",
    SCHEDULE_DAYS AS "排产天数",
    REMARK AS "备注",
    CREATE_TIME AS "创建时间",
    CREATE_BY AS "创建人",
    UPDATE_BY AS "更新人",
    UPDATE_TIME AS "更新时间"
FROM YONGHONG.QOS_BI_NEV_ECU_LINE_BASE_INPOT;

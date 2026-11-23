-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/产能规划/产线/机型分布/发动机/NE/NE产品机型分布表-总装
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: 41255a2b-d6e0-42c5-a35c-c8695f8bd60f
-- params: 
-- tables: YONGHONG.QOS_CNPG_CX_JXFB_NE_FDJ

SELECT 
    ID AS "主键ID",
    CREATE_TIME AS "创建时间",
    UPDATE_TIME AS "更新时间",
    MODEL_CATEGORY AS "机型类别",
    PRODUCT_CODE AS "产品代号",
    WORKSHOP AS "车间",
    PROD_LINE AS "生产线",
    case
    when CAPABILITY_STATUS = '量产' then '√'
    when CAPABILITY_STATUS = '需要恢复' then 'O'
    when CAPABILITY_STATUS = '不具备能力' then '×'
    else '×'
end as 能力状态,
    -- CAPABILITY_STATUS AS "能力状态",
    ENGINE_MODEL_MAPPING AS "对应发动机机型",
    SPECIAL_REQUIREMENT AS "特殊要求"
FROM YONGHONG.QOS_CNPG_CX_JXFB_NE_FDJ 
WHERE MODEL_CATEGORY = '总装';

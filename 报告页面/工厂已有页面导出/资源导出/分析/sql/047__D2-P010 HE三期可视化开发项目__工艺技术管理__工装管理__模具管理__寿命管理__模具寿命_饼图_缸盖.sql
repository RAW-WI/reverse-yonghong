-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/模具管理/寿命管理/模具寿命_饼图_缸盖
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: a7882032-19af-4c46-b7ee-310231b5efab
-- params: model_code2, workshop_name2
-- tables: YONGHONG.QOS_MOLD_LIFE_DETAIL_INPOT

WITH base AS (
  SELECT
    MOLD_TYPE,
    MODEL_CODE,
    WORKSHOP_NAME,
    MOLD_NO,
    USE_STATUS
  FROM YONGHONG.QOS_MOLD_LIFE_DETAIL_INPOT
  WHERE 1=1 
    and MOLD_STATUS = '在用'
  and mold_type LIKE '%缸盖浇注%'
    <model_code2>
    and model_code IN ?{model_code2}
    </model_code2>
    <workshop_name2>
    and workshop_name IN ?{workshop_name2}
    </workshop_name2>
)
SELECT
  MOLD_TYPE,
  MODEL_CODE,
  WORKSHOP_NAME,
  MOLD_NO,
  USE_STATUS,
  COUNT(*) AS STATUS_COUNT
FROM base
GROUP BY MOLD_TYPE, MODEL_CODE, WORKSHOP_NAME, MOLD_NO, USE_STATUS
ORDER BY MOLD_TYPE, MODEL_CODE, WORKSHOP_NAME, MOLD_NO, USE_STATUS;

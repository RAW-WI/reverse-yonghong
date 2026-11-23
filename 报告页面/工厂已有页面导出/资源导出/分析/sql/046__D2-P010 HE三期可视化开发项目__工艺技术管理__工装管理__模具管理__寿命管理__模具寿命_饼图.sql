-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/模具管理/寿命管理/模具寿命_饼图
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: 0dcafdd4-81b8-4a7e-afa8-5b46139beb04
-- params: model_code, workshop_name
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
    AND MOLD_STATUS = '在用'
    AND MOLD_TYPE LIKE '%压铸%'
    <model_code>
      AND model_code IN ?{model_code}
    </model_code>
    <workshop_name>
      AND workshop_name IN ?{workshop_name}
    </workshop_name>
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

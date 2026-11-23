-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/模具管理/寿命管理/模具寿命_缸盖
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: 2914966c-7eea-4ebf-b6cf-36c522e31e14
-- params: model_code2, workshop_name2
-- tables: YONGHONG.QOS_MOLD_LIFE_DETAIL_INPOT

WITH base_data AS (
  SELECT
    t.mold_type,
    t.model_code,
    t.workshop_name,
    t.mold_no,
    t.mold_status,
    NVL(t.insert_1_use_count, 0) AS insert_1_use_count,
    NVL(t.insert_2_use_count, 0) AS insert_2_use_count
  FROM YONGHONG.QOS_MOLD_LIFE_DETAIL_INPOT t
  WHERE t.mold_type LIKE '%缸盖浇注%'
    and t.MOLD_STATUS = '在用'
  <model_code2>
    and t.model_code IN ?{model_code2}
  </model_code2>
  <workshop_name2>
    and t.workshop_name IN ?{workshop_name2}
  </workshop_name2>
),
base_with_color AS (
  SELECT
    b.*,
    b.insert_1_use_count + b.insert_2_use_count AS total_use_count,
    CASE
      WHEN b.insert_2_use_count = 0 THEN
        CASE WHEN b.insert_1_use_count + b.insert_2_use_count > 70000 THEN '橙色' ELSE '绿色' END
      ELSE
        CASE
          WHEN b.insert_1_use_count + b.insert_2_use_count > 130000 THEN '橙色'
          WHEN b.insert_1_use_count + b.insert_2_use_count < 130000 THEN '蓝色'
          ELSE '绿色'
        END
    END AS insert_total_color
  FROM base_data b
)
SELECT *
FROM (
  SELECT
    b.mold_type                                 AS "模具类型",
    b.model_code                                AS "机型",
    b.workshop_name                             AS "车间",
    b.mold_no                                   AS "模具号",
    b.mold_status                               AS "状态",
    70000                                       AS "镶块寿命",
    130000                                      AS "模框设计寿命",
    '镶块1'                                    AS "镶块名称",
    b.insert_1_use_count                        AS "使用次数",
    b.total_use_count                           AS "镶块合计使用次数",
    b.insert_total_color                        AS "镶块合计颜色"
  FROM base_with_color b

  UNION ALL

  SELECT
    b.mold_type,
    b.model_code,
    b.workshop_name,
    b.mold_no,
    b.mold_status,
    70000,
    130000,
    '镶块2'                                    AS "镶块名称",
    b.insert_2_use_count                        AS "使用次数",
    b.total_use_count                           AS "镶块合计使用次数",
    b.insert_total_color                        AS "镶块合计颜色"
  FROM base_with_color b
)
ORDER BY
  "机型",
  "车间",
  "模具号",
  "镶块名称";

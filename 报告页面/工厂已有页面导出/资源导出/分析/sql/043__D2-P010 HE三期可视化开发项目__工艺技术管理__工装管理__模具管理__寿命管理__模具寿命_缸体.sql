-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/模具管理/寿命管理/模具寿命_缸体
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: 65589a6e-11f1-41cd-8ffb-870fd727cb24
-- params: model_code, workshop_name
-- tables: YONGHONG.QOS_MOLD_LIFE_DETAIL_INPOT

/* =========================================================
   需求1：缸体类模具状态（模具号粒度宽表）
   ---------------------------------------------------------
   数据范围：mold_type LIKE '%缸体%'
   说明：
     - 镶块1/2/3 共用“镶块设计寿命 INSERT_DESIGN_LIFE”
     - 镶块颜色：仅对“最新一个”有数值的镶块按设计寿命判断
       （使用次数 > 设计寿命 → 橙色，否则 → 绿色）
       更早的镶块恒输出灰色；无数值的镶块输出空
     - 三个镶块合计使用次数与“模框设计寿命 MOLD_FRAME_DESIGN_LIFE”比较
       （合计 > 模框设计寿命 → 红色，否则 → 绿色）
   参数：机型(model_code)、车间(workshop_name) 支持多选 IN 筛选
   ========================================================= */
WITH base_data AS (
  SELECT
    t.mold_type,
    t.model_code,
    t.workshop_name,
    t.mold_no,
    t.mold_status,
    NVL(t.mold_frame_design_life, 0) AS mold_frame_design_life,
    NVL(t.insert_1_use_count, 0)     AS insert_1_use_count,
    NVL(t.insert_2_use_count, 0)     AS insert_2_use_count,
    NVL(t.insert_3_use_count, 0)     AS insert_3_use_count,
    NVL(t.insert_design_life, 0)     AS insert_design_life
  FROM YONGHONG.QOS_MOLD_LIFE_DETAIL_INPOT t
  WHERE t.mold_type LIKE '%缸体%'
  and t.MOLD_STATUS = '在用'
  <model_code>
    and t.model_code IN ?{model_code}
  </model_code>
  <workshop_name>
    and t.workshop_name IN ?{workshop_name}
  </workshop_name>
)
SELECT
  b.mold_type              AS "模具类型",
  b.model_code             AS "机型",
  b.workshop_name          AS "车间",
  b.mold_no                AS "模具号",
  b.mold_status            AS "状态",
  b.insert_design_life     AS "镶块寿命",
  -- 使用次数为0时显示NULL
  CASE WHEN b.insert_1_use_count = 0 THEN NULL ELSE b.insert_1_use_count END AS "镶块1使用次数",
  CASE WHEN b.insert_2_use_count = 0 THEN NULL ELSE b.insert_2_use_count END AS "镶块2使用次数",
  CASE WHEN b.insert_3_use_count = 0 THEN NULL ELSE b.insert_3_use_count END AS "镶块3使用次数",
  -- 颜色判断逻辑不变（内部已处理0值返回NULL）
  CASE
    WHEN b.insert_1_use_count = 0 THEN NULL
    WHEN b.insert_2_use_count = 0 AND b.insert_3_use_count = 0 THEN
      CASE WHEN b.insert_1_use_count > b.insert_design_life THEN '橙色' ELSE '绿色' END
    ELSE '灰色'
  END                      AS "镶块1颜色",
  CASE
    WHEN b.insert_2_use_count = 0 THEN NULL
    WHEN b.insert_3_use_count = 0 THEN
      CASE WHEN b.insert_2_use_count > b.insert_design_life THEN '橙色' ELSE '绿色' END
    ELSE '灰色'
  END                      AS "镶块2颜色",
  CASE
    WHEN b.insert_3_use_count = 0 THEN NULL
    ELSE CASE WHEN b.insert_3_use_count > b.insert_design_life THEN '橙色' ELSE '绿色' END
  END                      AS "镶块3颜色",
  -- 合计使用次数：若三个都为0则显示NULL，否则显示数值
  CASE 
    WHEN b.insert_1_use_count + b.insert_2_use_count + b.insert_3_use_count = 0 THEN NULL
    ELSE b.insert_1_use_count + b.insert_2_use_count + b.insert_3_use_count
  END                      AS "镶块合计使用次数",
  b.mold_frame_design_life AS "模框设计寿命",
  -- 合计颜色：合计为0时理论上不会超过模框寿命，但为保持逻辑清晰，仍按规则返回绿色（或可按需调整）
  CASE
    WHEN b.insert_1_use_count + b.insert_2_use_count + b.insert_3_use_count > b.mold_frame_design_life THEN '红色'
    ELSE '绿色'
  END                      AS "镶块合计颜色"
FROM base_data b
ORDER BY
  b.model_code,
  b.workshop_name,
  b.mold_no;

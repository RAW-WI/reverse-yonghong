-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/模具管理/模修人员管理/工厂修模人员能力认证统计
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: 227224ea-98c2-4e2b-bc2a-f5de11093239
-- params: 
-- tables: ads_maf_xdl.ads_qos_moju_mold_efficiency_user_d_full


/* =========================================================
   查询二：工厂修模人员能力认证统计
   - 按 ability_level 统计人数
   - 同时输出原始层级值与中文映射结果
   ========================================================= */
WITH base_data AS (
  SELECT
    a.workshop_name,
    a.ability_level,
    a.user_no
  FROM ads_maf_xdl.ads_qos_moju_mold_efficiency_user_d_full a
  WHERE a.ds = '99991231'
    AND a.ability_level IS NOT NULL
    AND a.user_no IS NOT NULL
),
filtered_data AS (
  SELECT
    b.workshop_name,
    b.ability_level,
    b.user_no
  FROM base_data b
),
agg_data AS (
  SELECT
    f.ability_level,
    COUNT(1) AS ability_person_cnt,
     f.workshop_name
  FROM filtered_data f
  GROUP BY
    f.ability_level, f.workshop_name
),
total_data AS (
  SELECT
    COUNT(1) AS factory_person_total
  FROM filtered_data t
)
SELECT
  a.ability_level AS `能力层级原始值`,
  CASE a.ability_level
    WHEN '1' THEN '新人层'
    WHEN '2' THEN '主修层'
    WHEN '3' THEN '熟练层'
    ELSE '未知层级'
  END AS `能力层级中文`,
  a.ability_person_cnt AS `人数`,
  a.workshop_name AS `车间`,
  t.factory_person_total AS `工厂修模总人数`,
  ROUND(a.ability_person_cnt / NULLIF(t.factory_person_total, 0) * 100, 2) AS `人数占比`
FROM agg_data a
CROSS JOIN total_data t
ORDER BY
  CASE a.ability_level
    WHEN '1' THEN 1
    WHEN '2' THEN 2
    WHEN '3' THEN 3
    ELSE 99
  END;

-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/模具管理/模修人员管理/修模人员分布
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: 66584e43-ae53-4e6c-ae98-9044e8de9641
-- params: 
-- tables: ads_maf_xdl.ads_qos_moju_mold_efficiency_user_d_full

/* =========================================================
   查询一：修模人员分布
   - 按 workshop_name 统计修模人数
   - 同时输出工厂修模总人数与各车间占比
   ========================================================= */
WITH base_data AS (
  SELECT
    a.workshop_name,
    a.user_no
  FROM ads_maf_xdl.ads_qos_moju_mold_efficiency_user_d_full a
  WHERE a.ds = '99991231'
    AND a.workshop_name IS NOT NULL
    AND a.user_no IS NOT NULL
),
filtered_data AS (
  SELECT
    b.workshop_name,
    b.user_no
  FROM base_data b
),
agg_data AS (
  SELECT
    f.workshop_name,
    COUNT(1) AS workshop_person_cnt
  FROM filtered_data f
  GROUP BY
    f.workshop_name

  UNION ALL

  SELECT
    '全部' AS workshop_name,
    COUNT(1) AS workshop_person_cnt
  FROM filtered_data t
)
SELECT
  a.workshop_name AS `车间`,
  a.workshop_person_cnt AS `修模人数`
FROM agg_data a
ORDER BY
  CASE WHEN a.workshop_name = '全部' THEN 0 ELSE 1 END,
  a.workshop_person_cnt DESC,
  a.workshop_name ASC;

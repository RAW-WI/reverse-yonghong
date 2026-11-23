-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/产能规划/P计划产能分析/新能源/电池/明细
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: ac219481-3d54-400c-a310-66874df90e59
-- params: 
-- tables: QOS_BI_NEV_BAT_LINE_BASE_INPOT, QOS_BI_NEV_BAT_LINE_SERIES_RL, QOS_BI_NEV_BAT_DEMAND_INPOT


/* 查询2：明细（统计分组、项目、月份、数值） */
WITH l AS (
    SELECT
        line_name,
        line_name AS stat_group,
        jph * work_hour_per_shift * start_shift_cnt * schedule_days AS cap_num
    FROM QOS_BI_NEV_BAT_LINE_BASE_INPOT
),
s AS (
    SELECT DISTINCT
        line_name AS stat_group,
        demand_name
    FROM QOS_BI_NEV_BAT_LINE_SERIES_RL
),
sm AS (
    SELECT
        s.stat_group,
        s.demand_name,
        TRUNC(t.demand_date, 'MM') AS demand_month,
        SUM(t.demand_qty * t.demand_discount_rate) AS demand_series_num
    FROM s
    JOIN QOS_BI_NEV_BAT_DEMAND_INPOT t
      ON t.series_name = s.demand_name
    GROUP BY s.stat_group, s.demand_name, TRUNC(t.demand_date, 'MM')
),
dm AS (
    SELECT stat_group, demand_month, SUM(demand_series_num) AS demand_total_num
    FROM sm
    GROUP BY stat_group, demand_month
),
c AS (
    SELECT stat_group, SUM(cap_num) AS cap_total_num
    FROM l
    GROUP BY stat_group
),
r AS (
    SELECT stat_group, demand_month, demand_name || '需求' AS item_name, TO_CHAR(demand_series_num) AS value_num, 1 AS sort_no, demand_name AS sort_name
    FROM sm
    UNION ALL
    SELECT stat_group, demand_month, '需求合计', TO_CHAR(demand_total_num), 2, '需求合计' FROM dm
    UNION ALL
    SELECT d.stat_group, d.demand_month, l.line_name || '产能', TO_CHAR(l.cap_num), 3, l.line_name
    FROM dm d JOIN l ON d.stat_group = l.stat_group
    UNION ALL
    SELECT d.stat_group, d.demand_month, '产能合计', TO_CHAR(c.cap_total_num), 4, '产能合计'
    FROM dm d JOIN c ON d.stat_group = c.stat_group
    UNION ALL
    SELECT d.stat_group, d.demand_month, '产能缺口',
           TO_CHAR(CASE WHEN d.demand_total_num - c.cap_total_num > 0 THEN d.demand_total_num - c.cap_total_num ELSE NULL END),
           5, '产能缺口'
    FROM dm d JOIN c ON d.stat_group = c.stat_group
    UNION ALL
    SELECT d.stat_group, d.demand_month, '产能利用率',
           TO_CHAR(ROUND(d.demand_total_num / NULLIF(c.cap_total_num, 0) * 100, 2), 'FM9990.00') || '%',
           6, '产能利用率'
    FROM dm d JOIN c ON d.stat_group = c.stat_group
)
SELECT
    stat_group AS 统计分组,
    item_name AS 项目,
    TO_CHAR(demand_month, 'YYYY"年"MM"月"') AS 月份,
    value_num AS 数值,
    sort_no AS sort_no
FROM r
ORDER BY
    CASE stat_group WHEN '电驱一线' THEN 1 WHEN '电驱二线' THEN 2 WHEN '电驱三线' THEN 3 END,
    demand_month,
    sort_no,
    sort_name;

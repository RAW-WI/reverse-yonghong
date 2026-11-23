-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/产能规划/P计划产能分析/新能源/电池/产能匹配分析
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: 7bc99099-bbd1-4691-9b3f-5cd244e97f24
-- params: 
-- tables: QOS_BI_NEV_BAT_LINE_BASE_INPOT, QOS_BI_NEV_BAT_LINE_SERIES_RL, QOS_BI_NEV_BAT_DEMAND_INPOT

-- 新能源电驱 P111 产能匹配分析（精简版）
-- 口径：需求=SUM(DEMAND_QTY*DEMAND_DISCOUNT_RATE)；产能=JPH*WORK_HOUR_PER_SHIFT*START_SHIFT_CNT*SCHEDULE_DAYS

/* 查询1：图表（统计分组、月份、指标、数值、需求合计） */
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
d AS (
    SELECT
        s.stat_group,
        TRUNC(t.demand_date, 'MM') AS demand_month,
        SUM(t.demand_qty * t.demand_discount_rate) AS demand_total_num -- 需求合计 需求数*折扣
    FROM s
    JOIN QOS_BI_NEV_BAT_DEMAND_INPOT t
      ON t.series_name = s.demand_name
    GROUP BY s.stat_group, TRUNC(t.demand_date, 'MM')
),
c AS (
    SELECT stat_group, SUM(cap_num) AS cap_total_num
    FROM l
    GROUP BY stat_group
),
r AS (
    SELECT d.stat_group, d.demand_month, '产能合计' AS metric_name, c.cap_total_num AS metric_value_num
    FROM d JOIN c ON d.stat_group = c.stat_group
    UNION ALL
    SELECT d.stat_group, d.demand_month, '产能缺口' AS metric_name,
           CASE WHEN d.demand_total_num - c.cap_total_num > 0 THEN d.demand_total_num - c.cap_total_num ELSE 0 END AS metric_value_num
    FROM d JOIN c ON d.stat_group = c.stat_group
    UNION ALL
    SELECT d.stat_group, d.demand_month, '产能利用率' AS metric_name,
           d.demand_total_num / NULLIF(c.cap_total_num, 0) AS metric_value_num
    FROM d JOIN c ON d.stat_group = c.stat_group
)
SELECT
    r.stat_group AS 统计分组,
    TO_CHAR(r.demand_month, 'YYYY"年"MM"月"') AS 月份,
    r.metric_name AS 指标,
    r.metric_value_num AS 数值,
    d.demand_total_num AS 需求合计
FROM r
JOIN d
  ON r.stat_group = d.stat_group
 AND r.demand_month = d.demand_month
ORDER BY
    CASE r.stat_group WHEN '电驱一线' THEN 1 WHEN '电驱二线' THEN 2 WHEN '电驱三线' THEN 3 END,
    r.demand_month,
    CASE r.metric_name WHEN '产能合计' THEN 1 WHEN '产能缺口' THEN 2 WHEN '产能利用率' THEN 3 ELSE 4 END;

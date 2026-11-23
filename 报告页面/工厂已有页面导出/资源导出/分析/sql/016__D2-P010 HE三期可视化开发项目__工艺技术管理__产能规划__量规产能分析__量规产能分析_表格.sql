-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/产能规划/量规产能分析/量规产能分析_表格
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: 9b7ccf6e-7d14-4d33-a3ca-c471d74e8f55
-- params: 
-- tables: QOS_BI_NEV_GAUGE_CAPACITY_IMPORT


-- =========================================================
-- 查询2：对应 “## 2、图表计算”
-- 在查询1基础上改造：
-- 1) 缺口名称改为 “产线名 + 缺口”
-- 2) 缺口结果并入最终输出
-- 3) 每年每线产能（产线名 + 产能）并入最终输出
-- =========================================================
WITH cte_base AS (
    SELECT
        t.id,
        t.data_year,
        t.line_name,
        t.metric_name,
        t.value_num,
        t.capacity_num
    FROM QOS_BI_NEV_GAUGE_CAPACITY_IMPORT t
),
cte_line_capacity_raw AS (
    SELECT
        q.data_year,
        q.line_name,
        q.capacity_num,
        ROW_NUMBER() OVER (
            PARTITION BY q.data_year, q.line_name
            ORDER BY q.id
        ) AS rn
    FROM cte_base q
    WHERE q.capacity_num IS NOT NULL
),
cte_line_capacity AS (
    SELECT
        q.data_year,
        q.line_name,
        CASE
            WHEN q.capacity_num > 0 THEN q.capacity_num
            ELSE 0
        END AS line_capacity_num
    FROM cte_line_capacity_raw q
    WHERE q.rn = 1
),
cte_metric_value AS (
    SELECT
        q.data_year,
        q.line_name,
        q.metric_name,
        SUM(q.value_num) AS metric_value_num
    FROM cte_base q
    WHERE q.value_num IS NOT NULL
    GROUP BY
        q.data_year,
        q.line_name,
        q.metric_name
),
cte_line_metric_total AS (
    SELECT
        q.data_year,
        q.line_name,
        SUM(q.metric_value_num) AS metric_total_value_num
    FROM cte_metric_value q
    GROUP BY
        q.data_year,
        q.line_name
),
cte_gap AS (
    SELECT
        q.data_year,
        q.line_name,
        q.line_name || '缺口' AS metric_name,
        q.metric_total_value_num - c.line_capacity_num AS metric_value_num
    FROM cte_line_metric_total q
    INNER JOIN cte_line_capacity c
        ON q.data_year = c.data_year
       AND q.line_name = c.line_name
),
cte_capacity_output AS (
    SELECT
        q.data_year,
        q.line_name,
        q.line_name || '产能' AS metric_name,
        q.line_capacity_num AS metric_value_num
    FROM cte_line_capacity q
),
cte_result_2 AS (
    SELECT
        q.data_year,
        q.line_name,
        q.metric_name,
        q.metric_value_num
    FROM cte_metric_value q

    UNION ALL

    SELECT
        q.data_year,
        q.line_name,
        q.metric_name,
           CASE WHEN q.metric_value_num >0 THEN q.metric_value_num ELSE 0 END as metric_value_num
    FROM cte_gap q

    UNION ALL

    SELECT
        q.data_year,
        q.line_name,
        q.metric_name,
        q.metric_value_num
    FROM cte_capacity_output q
)
SELECT
    q.metric_name AS 产品,
    q.line_name AS 产线,
    q.data_year AS 年份,
    q.metric_value_num AS 产量
FROM cte_result_2 q
ORDER BY
    q.data_year,
    q.line_name,
    q.metric_name;

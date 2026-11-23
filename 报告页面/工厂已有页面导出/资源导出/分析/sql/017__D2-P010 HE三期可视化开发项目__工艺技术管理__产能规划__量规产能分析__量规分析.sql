-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/产能规划/量规产能分析/量规分析
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: a4abc282-f7e4-41a8-b8d7-90215c1e8348
-- params: 
-- tables: QOS_BI_NEV_GAUGE_CAPACITY_IMPORT

-- =========================================================
-- 查询1：对应 “## 1、图表计算 - 新能源量规产能分析”
-- 输出：指标、产线、年份、数值
-- 规则：
-- 1) 按 DATA_YEAR + LINE_NAME 取第一条产能（按ID最小）
-- 2) 产能先做正负截断（<=0按0）
-- 3) 统计每年每线每指标数值（VALUE_NUM）
-- 4) 缺口 = 各指标数值合计 - 产线产能，缺口名称固定为“缺口”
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
        '缺口' AS metric_name,
        q.metric_total_value_num - c.line_capacity_num AS metric_value_num
    FROM cte_line_metric_total q
    INNER JOIN cte_line_capacity c
        ON q.data_year = c.data_year
       AND q.line_name = c.line_name
),
cte_result_1 AS (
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
)
SELECT
    q.metric_name AS 产品,
    q.line_name AS 产线,
    q.data_year AS 年份,
    q.metric_value_num AS 产量
FROM cte_result_1 q
ORDER BY
    q.data_year,
    q.line_name,
    CASE WHEN q.metric_name = '缺口' THEN 999 ELSE 1 END,
    q.metric_name;

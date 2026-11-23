-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/产能规划/量规产能分析/发动机/发动机量规产能分析
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: ee98106d-986c-4146-a5d7-7dfc51546667
-- params: 
-- tables: QOS_BI_FDJ_GAUGE_MAX_CAPACITY_IMPORT, QOS_BI_FDJ_GAUGE_DEMAND_CAPACITY_IMPORT

-- =========================================================
-- 图表计算：发动机量规产能分析
-- 输出字段：年份、产品、车间、产线、最大产能、需求
-- 业务规则：
-- 1) 年份来自需求表，通过“产品归一编码”与最大产能表匹配后扩展到各产线
-- 2) 拼接规则：
--    - 产品：产品
--    - 车间：产品 + 车间（缺口行固定输出“缺口”）
--    - 产线：产品 + 车间 + 产线（缺口行固定输出“缺口”）
-- 3) 缺口不单独输出字段，作为一条“产线”明细输出
-- 4) 缺口计算：需求产能 - 最大产能；若结果 < 0 则置为 0
-- =========================================================

WITH cte_capacity_source AS (
    -- 步骤1：读取最大产能基础数据，并提取产品归一编码（EA/NE/HE）
    SELECT
        t.product_name,
        t.workshop,
        t.prod_line,
        t.max_capacity,
        t.product_name AS product_code
    FROM QOS_BI_FDJ_GAUGE_MAX_CAPACITY_IMPORT t
),
cte_demand_source AS (
    -- 步骤2：读取需求基础数据，并提取产品归一编码（EA/NE/HE）
    SELECT
        t.data_year,
        t.product_name,
        t.demand_capacity,
        t.product_name AS product_code
    FROM QOS_BI_FDJ_GAUGE_DEMAND_CAPACITY_IMPORT t
),
cte_year_product_demand AS (
    -- 步骤3：聚合到“年份+产品归一编码”粒度，得到年度需求值
    SELECT
        q.data_year,
        q.product_code,
        SUM(q.demand_capacity) AS demand_capacity_num
    FROM cte_demand_source q
    GROUP BY
        q.data_year,
        q.product_code
),
cte_capacity_expand AS (
    -- 步骤4：按产品编码关联需求，把年份扩展到最大产能明细
    SELECT
        d.data_year,
        c.product_name,
        c.workshop,
        c.prod_line,
        d.demand_capacity_num,
        SUM(c.max_capacity) AS max_capacity_num
    FROM cte_capacity_source c
    INNER JOIN cte_year_product_demand d
        ON c.product_code = d.product_code
    GROUP BY
        d.data_year,
        c.product_name,
        c.workshop,
        c.prod_line,
        d.demand_capacity_num
),
cte_workshop_capacity_total AS (
    -- 步骤5：汇总到“年份+产品+车间”粒度，用于计算缺口
    SELECT
        q.data_year,
        q.product_name,
        q.workshop,
        MAX(q.demand_capacity_num) AS demand_capacity_num,
        SUM(q.max_capacity_num) AS workshop_capacity_num
    FROM cte_capacity_expand q
    GROUP BY
        q.data_year,
        q.product_name,
        q.workshop
),
cte_gap_rows AS (
    -- 步骤6：计算缺口明细（缺口 = 需求 - 最大产能，不足0按0）
    SELECT
        q.data_year,
        q.product_name,
        q.workshop,
        '缺口' AS prod_line,
        CASE
            WHEN q.demand_capacity_num - q.workshop_capacity_num > 0 THEN q.demand_capacity_num - q.workshop_capacity_num
            ELSE 0
        END AS max_capacity_num,
        q.demand_capacity_num
    FROM cte_workshop_capacity_total q
),
cte_final_union AS (
    -- 步骤7：合并正常产线与缺口产线，形成最终图表明细
    SELECT
        q.data_year,
        q.product_name,
        q.workshop,
        q.prod_line,
        q.max_capacity_num,
        q.demand_capacity_num
    FROM cte_capacity_expand q

    UNION ALL

    SELECT
        q.data_year,
        q.product_name,
        q.workshop,
        q.prod_line,
        q.max_capacity_num,
        q.demand_capacity_num
    FROM cte_gap_rows q
)
SELECT
    q.data_year AS 年份,
    q.product_name AS 产品,
 q.product_name || q.workshop
    AS 车间,
    CASE
        WHEN q.prod_line = '缺口' THEN '缺口'
        ELSE q.product_name || q.workshop || q.prod_line
    END AS 产线,
    q.max_capacity_num AS 最大产能,
    q.demand_capacity_num AS 需求
FROM cte_final_union q
ORDER BY
    q.data_year,
    q.product_name,
    q.workshop,
    CASE WHEN q.prod_line = '缺口' THEN 999 ELSE 1 END,
    q.prod_line;

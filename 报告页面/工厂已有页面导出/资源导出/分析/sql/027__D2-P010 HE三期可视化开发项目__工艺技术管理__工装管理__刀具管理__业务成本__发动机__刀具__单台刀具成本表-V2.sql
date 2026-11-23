-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/刀具管理/业务成本/发动机/刀具/单台刀具成本表-V2
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: 93b7de9e-a7d7-40f5-9c5f-cc33ff66f064
-- params: 
-- tables: ads_maf_xdl.ads_tool_engineer_cost_d_full, ads_maf_xdl.tool_engineer_cost_target

-- SelectDB/永洪BI查询：基于ADS当前年度结果和手工维护价，还原改造前的刀具业务成本输出口径。
-- 当前年度的月度、系列累计、线边库累计均直接取ads_dwd_tool_engineer_cost_d_full。
-- 上一年度单价统一取tool_engineer_cost_target.front_year_price，不再使用当前物料价格反算历史成本。
-- last_year_unit_cost在所有当前年度行上回填；月度产线组成本超过维护价时输出“超过上一年度”。
-- 上一年度“年累计”展示行按当前年度已有的系列+产品组合补回；无法从维护表取得的数量、金额及产量字段置空。
-- 使用约束：整条SQL末尾不加分号，避免永洪取元数据时追加LIMIT语句失败。
WITH current_cost AS (
    -- 1. 仅读取ADS全量分区中的当前年度三类结果，显式列出全部字段并保持线上表字段顺序。
    SELECT
        a.tool_year,
        a.tool_month,
        a.series,
        a.tool_type,
        a.period,
        a.tool_cost,
        a.job_name,
        a.batch_dt,
        a.auxiliary_type,
        a.product_line_side_name,
        a.stat_type,
        a.without_physical_count,
        a.total_cost,
        a.total_yield,
        a.last_year_unit_cost,
        a.cost_status,
        a.missing_price_count,
        a.product_type,
        a.line_side_warehouse_name,
        a.scrap_count,
        a.without_physical_cost,
        a.scrap_cost,
        a.ds
    FROM ads_maf_xdl.ads_tool_engineer_cost_d_full a
    WHERE a.ds = '99991231'
      AND a.tool_year = DATE_FORMAT(CURRENT_DATE(), '%Y')
),
current_output AS (
    -- 2. 用系列+产品关联维护表，为当前年度所有行回填上一年度单价。
    --    变色条件原样迁入BI：仅stat_type为“产线组”或当年“年线边库累计”标签的行参与比较。
    SELECT
        a.tool_year AS tool_year,
        a.tool_month AS tool_month,
        a.series AS series,
        a.tool_type AS tool_type,
        a.period AS period,
        a.tool_cost AS tool_cost,
        a.job_name AS job_name,
        a.batch_dt AS batch_dt,
        a.auxiliary_type AS auxiliary_type,
        a.product_line_side_name AS product_line_side_name,
        a.stat_type AS stat_type,
        a.without_physical_count AS without_physical_count,
        a.total_cost AS total_cost,
        a.total_yield AS total_yield,
        CAST(t.front_year_price AS DECIMAL(28, 12)) AS last_year_unit_cost,
        CASE
            WHEN (
                    a.stat_type = '产线组'
                    OR a.stat_type = CONCAT(DATE_FORMAT(CURRENT_DATE(), '%y'), '年线边库累计')
                 )
                 AND a.tool_cost > t.front_year_price
                THEN '超过上一年度'
            ELSE '正常'
        END AS cost_status,
        a.missing_price_count AS missing_price_count,
        a.product_type AS product_type,
        a.line_side_warehouse_name AS line_side_warehouse_name,
        a.scrap_count AS scrap_count,
        a.without_physical_cost AS without_physical_cost,
        a.scrap_cost AS scrap_cost,
        a.ds AS ds
    FROM current_cost a
    LEFT JOIN ads_maf_xdl.tool_engineer_cost_target t
      ON a.auxiliary_type = t.series
     AND a.product_type = t.product
),
current_series_product AS (
    -- 3. 从当前年度结果提取系列+产品组合，确保补出的上一年度行集合与现有业务维度一致。
    SELECT
        auxiliary_type,
        product_type
    FROM current_cost
    GROUP BY
        auxiliary_type,
        product_type
),
previous_year_output AS (
    -- 4. 用维护价补回上一年度系列累计展示行；维护表无法提供的事实指标按原表类型置为NULL。
    SELECT
        CAST(YEAR(CURRENT_DATE()) - 1 AS CHAR) AS tool_year,
        CONCAT(DATE_FORMAT(DATE_SUB(CURRENT_DATE(), INTERVAL 1 YEAR), '%y'), '年累计') AS tool_month,
        CAST(NULL AS VARCHAR(512)) AS series,
        CAST(NULL AS VARCHAR(1024)) AS tool_type,
        CAST(NULL AS VARCHAR(1024)) AS period,
        CAST(t.front_year_price AS DECIMAL(28, 12)) AS tool_cost,
        'job_dwd_tool_engineer_cost_d_full' AS job_name,
        DATE_FORMAT(CURRENT_DATE(), '%Y-%m-%d') AS batch_dt,
        k.auxiliary_type AS auxiliary_type,
        CAST(NULL AS VARCHAR(256)) AS product_line_side_name,
        '系列' AS stat_type,
        CAST(NULL AS DECIMAL(22, 0)) AS without_physical_count,
        CAST(NULL AS DECIMAL(28, 4)) AS total_cost,
        CAST(NULL AS DECIMAL(22, 0)) AS total_yield,
        CAST(t.front_year_price AS DECIMAL(28, 12)) AS last_year_unit_cost,
        '正常' AS cost_status,
        CAST(NULL AS DECIMAL(22, 0)) AS missing_price_count,
        k.product_type AS product_type,
        CAST(NULL AS VARCHAR(2048)) AS line_side_warehouse_name,
        CAST(NULL AS DECIMAL(22, 0)) AS scrap_count,
        CAST(NULL AS DECIMAL(28, 4)) AS without_physical_cost,
        CAST(NULL AS DECIMAL(28, 4)) AS scrap_cost,
        '99991231' AS ds
    FROM current_series_product k
    LEFT JOIN ads_maf_xdl.tool_engineer_cost_target t
      ON k.auxiliary_type = t.series
     AND k.product_type = t.product
)
-- 5. 按线上表原字段顺序合并当前年度结果和补回的上一年度累计行，BI现有字段映射无需调整。
SELECT
    tool_year,
    tool_month,
    series,
    tool_type,
    period,
    tool_cost,
    job_name,
    batch_dt,
    auxiliary_type,
    product_line_side_name,
    stat_type,
    without_physical_count,
    total_cost,
    total_yield,
    last_year_unit_cost,
    cost_status,
    missing_price_count,
    product_type,
    line_side_warehouse_name,
    scrap_count,
    without_physical_cost,
    scrap_cost,
    ds
FROM current_output
UNION ALL
SELECT
    tool_year,
    tool_month,
    series,
    tool_type,
    period,
    tool_cost,
    job_name,
    batch_dt,
    auxiliary_type,
    product_line_side_name,
    stat_type,
    without_physical_count,
    total_cost,
    total_yield,
    last_year_unit_cost,
    cost_status,
    missing_price_count,
    product_type,
    line_side_warehouse_name,
    scrap_count,
    without_physical_cost,
    scrap_cost,
    ds
FROM previous_year_output

-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/刀具管理/业务成本/发动机/刀辅具/单台成本目标达成健康表
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: 288e2d38-bb33-4441-bf87-f25cdf0f585b
-- params: 
-- tables: ads_maf_xdl.ads_tool_engineer_cost_d_full, ads_maf_xdl.tool_engineer_cost_target

-- SelectDB 查询：单台成本目标达成健康表（月度长表）
-- 输出粒度：当前年度 + 系列 + 产品 + 产线 + 月份。
-- 百分比口径：实际单台成本 / 目标单台成本 * 100；结果大于100表示超过目标。
-- 目标未维护时目标值及已有成本对应的百分比均按0输出。
-- 月份口径：固定展开1至12月，源表尚未产生的月份同样占位输出，当月百分比为空。
-- 累计口径：产线累计直接取“年线边库累计”行的tool_cost，产品累计直接取“年累计”行的tool_cost。
-- 排序口径：系列 NE -> HE -> EA；产品 缸体 -> 缸盖 -> 曲轴 -> 凸轮轴；
--          产线按名称首字中文数字 一 -> 二 -> 三；未列出的取值统一排在最后，月份按1至12月。
-- 排序字段：与月份序号同口径，输出系列序号、产品序号、产线序号，供BI直接取值排序。
-- 使用约束：整条SQL末尾不加分号，最后一行也不要写行尾注释
--          （永洪取元数据时会在SQL末尾直接拼接 LIMIT 1，分号或行尾注释都会破坏该语句）。
WITH current_year_cost AS (
    -- 仅读取当前年度全量分区，保留月度、产线累计和产品累计三类结果。
    SELECT
        tool_year,
        tool_month,
        auxiliary_type,
        product_type,
        product_line_side_name,
        line_side_warehouse_name,
        stat_type,
        tool_cost
    FROM ads_maf_xdl.ads_tool_engineer_cost_d_full
    WHERE ds = '99991231'
      AND tool_year = DATE_FORMAT(CURRENT_DATE(), '%Y')
      AND auxiliary_type IS NOT NULL
      AND product_type IS NOT NULL
),
month_dim AS (
    -- 固定生成1至12月共12行，作为月份展示的完整骨架，不依赖源表已有月份。
    SELECT CAST(1 AS INT) AS month_no, CAST('1月' AS VARCHAR(8)) AS tool_month
    UNION ALL SELECT 2, '2月'
    UNION ALL SELECT 3, '3月'
    UNION ALL SELECT 4, '4月'
    UNION ALL SELECT 5, '5月'
    UNION ALL SELECT 6, '6月'
    UNION ALL SELECT 7, '7月'
    UNION ALL SELECT 8, '8月'
    UNION ALL SELECT 9, '9月'
    UNION ALL SELECT 10, '10月'
    UNION ALL SELECT 11, '11月'
    UNION ALL SELECT 12, '12月'
),
monthly_cost AS (
    -- 月份保留为行，每行对应一个“系列 + 产品 + 产线 + 月份”的单台成本。
    SELECT
        tool_year,
        auxiliary_type,
        product_type,
        product_line_side_name,
        tool_month,
        tool_cost AS monthly_cost
    FROM current_year_cost
    WHERE stat_type = '产线组'
      AND product_line_side_name IS NOT NULL
      AND tool_month IN (
          '1月', '2月', '3月', '4月', '5月', '6月',
          '7月', '8月', '9月', '10月', '11月', '12月'
      )
),
monthly_line_key AS (
    -- 当前年度已产生月度数据的“系列 + 产品 + 产线”组合，是月份展开的业务基准；
    -- 只用月度行取组合，保证与改造前输出的产线集合完全一致。
    SELECT
        tool_year,
        auxiliary_type,
        product_type,
        product_line_side_name
    FROM monthly_cost
    GROUP BY
        tool_year,
        auxiliary_type,
        product_type,
        product_line_side_name
),
line_month_grid AS (
    -- 将产线组合与1至12月展开，得到完整的产线月份骨架；
    -- month_dim 仅12行，此处为维度补全，不构成业务笛卡尔积。
    SELECT
        k.tool_year,
        k.auxiliary_type,
        k.product_type,
        k.product_line_side_name,
        d.tool_month,
        d.month_no
    FROM monthly_line_key k
    CROSS JOIN month_dim d
),
monthly_filled AS (
    -- 以12个月骨架为主表左连实际月度成本，源表未产生的月份 monthly_cost 为空。
    SELECT
        g.tool_year,
        g.auxiliary_type,
        g.product_type,
        g.product_line_side_name,
        g.tool_month,
        g.month_no,
        m.monthly_cost
    FROM line_month_grid g
    LEFT JOIN monthly_cost m
      ON g.tool_year = m.tool_year
     AND g.auxiliary_type = m.auxiliary_type
     AND g.product_type = m.product_type
     AND g.product_line_side_name = m.product_line_side_name
     AND g.tool_month = m.tool_month
),
line_cumulative_cost AS (
    -- tool_month包含“年线边库累计”时，tool_cost已经是上游计算完成的产线累计单台成本；
    -- 此处按product_line_side_name保留产线关联键，直接取tool_cost与目标成本计算达成率，不再二次汇总。
    SELECT
        tool_year,
        auxiliary_type,
        product_type,
        product_line_side_name,
        tool_cost AS line_cumulative_cost
    FROM current_year_cost
    WHERE line_side_warehouse_name IS NOT NULL
      AND tool_month LIKE '%年线边库累计%'
),
product_cumulative_cost AS (
    -- tool_month包含“年累计”时，tool_cost已经是上游计算完成的产品累计单台成本；
    -- 产品累计行没有产线，直接取tool_cost与目标成本计算达成率，不再二次汇总。
    SELECT
        tool_year,
        auxiliary_type,
        product_type,
        tool_cost AS product_cumulative_cost
    FROM current_year_cost
    WHERE product_line_side_name IS NULL
      AND tool_month LIKE '%年累计%'
),
base_metrics AS (
    -- 按“系列 + 产品”关联手工目标值，并将两个累计口径补充到每个月份行；
    -- 两个累计值在同产线的12个月行上重复，保证BI折线在整年范围内连续。
    SELECT
        f.tool_year,
        f.auxiliary_type AS series,
        f.product_type AS product,
        COALESCE(t.target_cost, CAST(0 AS DECIMAL(10, 2))) AS target_cost,
        p.product_cumulative_cost,
        f.product_line_side_name,
        l.line_cumulative_cost,
        f.tool_month,
        f.month_no,
        f.monthly_cost
    FROM monthly_filled f
    LEFT JOIN line_cumulative_cost l
      ON f.tool_year = l.tool_year
     AND f.auxiliary_type = l.auxiliary_type
     AND f.product_type = l.product_type
     AND f.product_line_side_name = l.product_line_side_name
    LEFT JOIN product_cumulative_cost p
      ON f.tool_year = p.tool_year
     AND f.auxiliary_type = p.auxiliary_type
     AND f.product_type = p.product_type
    LEFT JOIN ads_maf_xdl.tool_engineer_cost_target t
      ON f.auxiliary_type = t.series
     AND f.product_type = t.product
),
percentage_metrics AS (
    -- 将产品累计、产线累计和当月单台成本统一换算为目标达成百分比；
    -- 当月无成本（含尚未产生的月份）时不参与换算，保持为空。
    SELECT
        tool_year,
        series,
        product,
        target_cost,
        product_line_side_name,
        tool_month,
        month_no,
        CASE
            WHEN product_cumulative_cost IS NULL THEN NULL
            WHEN target_cost > 0 THEN ROUND(product_cumulative_cost / target_cost * 100, 2)
            ELSE CAST(0 AS DECIMAL(18, 2))
        END AS product_cumulative_pct,
        CASE
            WHEN line_cumulative_cost IS NULL THEN NULL
            WHEN target_cost > 0 THEN ROUND(line_cumulative_cost / target_cost * 100, 2)
            ELSE CAST(0 AS DECIMAL(18, 2))
        END AS line_cumulative_pct,
        CASE
            WHEN monthly_cost IS NULL THEN NULL
            WHEN target_cost > 0 THEN ROUND(monthly_cost / target_cost * 100, 2)
            ELSE CAST(0 AS DECIMAL(18, 2))
        END AS monthly_pct
    FROM base_metrics
)
SELECT
    tool_year AS `统计年度`, -- 当前统计年度
    series AS `系列`, -- 系列
    CASE
        WHEN series = 'NE' THEN 1
        WHEN series = 'HE' THEN 2
        WHEN series = 'EA' THEN 3
        ELSE 99
    END AS `系列序号`, -- 系列排序：NE=1、HE=2、EA=3，未列出的系列为99
    product AS `产品`, -- 产品
    CASE
        WHEN product = '缸体' THEN 1
        WHEN product = '缸盖' THEN 2
        WHEN product = '曲轴' THEN 3
        WHEN product = '凸轮轴' THEN 4
        ELSE 99
    END AS `产品序号`, -- 产品排序：缸体=1、缸盖=2、曲轴=3、凸轮轴=4，未列出的产品为99
    target_cost AS `目标单台成本`, -- 目标单台成本，未维护时为0
    product_cumulative_pct AS `产品累计达成率`, -- 产品累计目标达成百分比
    CASE WHEN product_cumulative_pct > 100 THEN 1 ELSE 0 END AS `产品累计超目标标识`, -- 产品累计是否超目标：1是，0否
    product_line_side_name AS `产线`, -- 产线，取源表product_line_side_name
    CASE
        WHEN LEFT(product_line_side_name, 1) = '一' THEN 1
        WHEN LEFT(product_line_side_name, 1) = '二' THEN 2
        WHEN LEFT(product_line_side_name, 1) = '三' THEN 3
        ELSE 99
    END AS `产线序号`, -- 产线排序：按名称首字中文数字 一=1、二=2、三=3，非中文数字开头为99
    line_cumulative_pct AS `产线累计达成率`, -- 产线累计目标达成百分比
    CASE WHEN line_cumulative_pct > 100 THEN 1 ELSE 0 END AS `产线累计超目标标识`, -- 产线累计是否超目标：1是，0否
    tool_month AS `月份`, -- 月份名称，如1月、2月；源表尚未产生的月份同样占位输出
    month_no AS `月份序号`, -- 月份序号，用于BI按自然月份排序
    monthly_pct AS `当月达成率`, -- 当月目标达成百分比；当月无成本时为空
    CASE WHEN monthly_pct > 100 THEN 1 ELSE 0 END AS `当月超目标标识` -- 当月是否超目标：1是，0否
FROM percentage_metrics
ORDER BY
    `系列序号`, -- 系列按 NE -> HE -> EA
    `产品序号`, -- 产品按 缸体 -> 缸盖 -> 曲轴 -> 凸轮轴
    `产线序号`, -- 产线按首字中文数字 一 -> 二 -> 三
    `产线`, -- 同档产线内按名称稳定排序
    `月份序号`

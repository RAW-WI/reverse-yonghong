-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/刀具管理/业务成本/发动机/刀辅具/单台刀具成本表-V2-连表
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: b807f224-9bad-4d92-b718-dc6af7c7193c
-- params: 
-- tables: ads_maf_xdl.ads_tool_engineer_cost_d_full, ads_maf_xdl.tool_engineer_cost_target

WITH base AS (
    SELECT
        a.*,
        ROW_NUMBER() OVER (
            PARTITION BY
                a.tool_year,
                a.tool_month,
                a.auxiliary_type,
                a.product_type,
                a.stat_type
            ORDER BY
                a.product_line_side_name,
                a.period
        ) AS target_rn
    FROM ads_maf_xdl.ads_tool_engineer_cost_d_full a
    WHERE a.ds = '99991231'
)

SELECT
    a.*,
    CASE
        -- 产线组：只有第一条赋目标值
        WHEN a.stat_type = '产线组' THEN
            CASE
                WHEN a.target_rn = 1
                    THEN COALESCE(t.target_cost, 0)
                ELSE 0
            END

        -- 非产线组：正常映射目标值
        ELSE COALESCE(t.target_cost, 0)
    END AS target_cost

FROM base a
LEFT JOIN ads_maf_xdl.tool_engineer_cost_target t
    ON a.auxiliary_type = t.series
   AND a.product_type = t.product;

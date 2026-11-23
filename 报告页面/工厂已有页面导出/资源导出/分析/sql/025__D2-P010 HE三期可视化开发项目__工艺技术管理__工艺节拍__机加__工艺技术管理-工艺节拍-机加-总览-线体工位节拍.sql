-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工艺节拍/机加/工艺技术管理-工艺节拍-机加-总览-线体工位节拍
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: 84ef38e7-5a30-4ed5-901f-7c9d6021c6c1
-- params: 
-- tables: ads_maf_xdl.ads_he3mes_prc_pmc_mid_jph_rec_proc_all_d_inc

WITH base_data_raw AS (
    -- 1. 基础清洗，并提取工位组（工位编码去掉末尾字母即为工位组）
    SELECT
        DATE_FORMAT(creation_date, '%Y-%m') AS month,
        workshop_name,
        line_name,
        product_name,
        workstation_name,
        workstation_code,
        CAST(loop_date AS DOUBLE) AS loop_date,
        CAST(now_loop_date AS DOUBLE) AS now_loop_date,
        CASE
            WHEN workstation_code RLIKE '[A-Z]$'
            THEN SUBSTRING(workstation_code, 1, LENGTH(workstation_code) - 1)
            ELSE workstation_code
        END AS workstation_group
    FROM ads_maf_xdl.ads_he3mes_prc_pmc_mid_jph_rec_proc_all_d_inc
    WHERE workshop_name = '机加三车间'
        AND is_delete = 0
        AND creation_date IS NOT NULL
     --    AND workstation_code IS NOT NULL
               --   AND workstation_name IS NOT NULL
        AND now_loop_date IS NOT NULL
        AND loop_date IS NOT NULL
        AND CAST(now_loop_date AS DOUBLE) > 0
),

parallel_stats AS (
    -- 2. 计算每个工位组内不同工位编码的数量（并行工位数）
    SELECT
        workstation_group,
        COUNT(*) AS parallel_count
    FROM (
        SELECT DISTINCT workstation_group, workstation_code
        FROM base_data_raw
    ) distinct_workstations
    GROUP BY workstation_group
),

base_data AS (
    -- 3. 节拍调整：now_loop_date 除以并行工位数
    SELECT
        b.month,
        b.workshop_name,
        b.line_name,
        b.product_name,
        b.workstation_name,
        b.workstation_group,
        b.loop_date,
        b.now_loop_date / p.parallel_count AS now_loop_date
    FROM base_data_raw b
    JOIN parallel_stats p ON b.workstation_group = p.workstation_group
),

percentile_data AS (
    -- 4. 按工位组计算调整后 now_loop_date 的 P40 和 P60
    SELECT
        month,
        workshop_name,
        line_name,
        product_name,
        workstation_group,
        PERCENTILE_APPROX(now_loop_date, 0.4) AS now_loop_date_p40,
        PERCENTILE_APPROX(now_loop_date, 0.6) AS now_loop_date_p60
    FROM base_data
    GROUP BY
        month,
        workshop_name,
        line_name,
        product_name,
        workstation_group
),

filtered_data AS (
    -- 5. 只保留调整后 now_loop_date 位于 P40 和 P60 之间的数据
    SELECT
        b.month,
        b.line_name,
        b.workstation_name,
        b.now_loop_date
    FROM base_data b
    INNER JOIN percentile_data p
        ON b.month = p.month
        AND b.workshop_name <=> p.workshop_name
        AND b.line_name <=> p.line_name
        AND b.product_name <=> p.product_name
        AND b.workstation_group <=> p.workstation_group
    WHERE b.now_loop_date >= p.now_loop_date_p40
        AND b.now_loop_date <= p.now_loop_date_p60
)

-- 6. 按月份、产线、工位统计平均节拍
SELECT
    month,
    line_name,
    workstation_name,
    ROUND(AVG(now_loop_date), 2) AS avg_now_loop_date
FROM filtered_data
GROUP BY
    month,
    line_name,
    workstation_name
ORDER BY
    month DESC,
    line_name,
    workstation_name;

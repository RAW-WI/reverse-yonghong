-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/模具管理/寿命管理/模次利用率
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: af14ee8b-fb96-4363-9d67-2125e6b5bdae
-- params: 
-- tables: YONGHONG.QOS_MOLD_LIFE_DETAIL_INPOT

/* ============================================================
   查询三：模次利用率 — 整合查询（多层级 UNION ALL）

   下钻层级：
     第一层 drill_level='系列汇总'  → 按系列聚合
     第二层 drill_level='类型汇总'  → 按系列+模具类型聚合
     第三层 drill_level='机型汇总'  → 按系列+模具类型+机型聚合
     第四层 drill_level='模具明细'  → 按模具号明细

   注意：
     mold_frame_use_count
     mold_frame_design_life
     均不参与模次利用率计算。

   ============================================================

   镶块利用率计算规则：

   一、缸体类压铸 / 壳体类压铸

     只有镶块1：
       镶块1使用模次
       -------------------
       1 × 镶块设计寿命

     存在镶块2：
       镶块1 + 镶块2
       -------------------
       2 × 镶块设计寿命

     存在镶块3：
       镶块1 + 镶块2 + 镶块3
       -------------------------
       3 × 镶块设计寿命


   二、缸盖制芯 / 缸盖浇注

       镶块1 + 镶块2
       ----------------
       镶块设计寿命


   三、超过100%：

     汇总层：
       >100% 拆分成
       100%
       +
       超出100%的部分

     模具明细层：
       不拆分，直接显示真实利用率

   ============================================================ */

WITH base_data AS (

    SELECT
        t.series_name,
        t.mold_type,
        t.model_code,
        t.workshop_name,
        t.mold_no,

        NVL(t.insert_1_use_count, 0) AS insert_1_use_count,
        NVL(t.insert_2_use_count, 0) AS insert_2_use_count,
        NVL(t.insert_3_use_count, 0) AS insert_3_use_count,
        NVL(t.insert_design_life, 0) AS insert_design_life,

        /* =====================================================
           有效使用模次
           ===================================================== */
        CASE

            /* 缸体类压铸 / 壳体类压铸 */
            WHEN t.mold_type IN (
                '缸体类压铸',
                '壳体类压铸'
            )
            THEN
                  NVL(t.insert_1_use_count, 0)
                + NVL(t.insert_2_use_count, 0)
                + NVL(t.insert_3_use_count, 0)

            /* 缸盖制芯 / 缸盖浇注 */
            WHEN t.mold_type IN (
                '缸盖制芯',
                '缸盖浇注'
            )
            THEN
                  NVL(t.insert_1_use_count, 0)
                + NVL(t.insert_2_use_count, 0)

            ELSE 0

        END AS effective_use_count,


        /* =====================================================
           有效设计寿命
           ===================================================== */
        CASE

            /* 缸体类压铸 / 壳体类压铸 */
            WHEN t.mold_type IN (
                '缸体类压铸',
                '壳体类压铸'
            )
            THEN
                NVL(t.insert_design_life, 0)
                *
                CASE
                    WHEN NVL(t.insert_3_use_count, 0) > 0
                        THEN 3

                    WHEN NVL(t.insert_2_use_count, 0) > 0
                        THEN 2

                    ELSE 1
                END

            /* 缸盖制芯 / 缸盖浇注 */
            WHEN t.mold_type IN (
                '缸盖制芯',
                '缸盖浇注'
            )
            THEN
                NVL(t.insert_design_life, 0)

            ELSE 0

        END AS effective_design_life


    FROM YONGHONG.QOS_MOLD_LIFE_DETAIL_INPOT t

   -- WHERE t.mold_status = '在用'

      /* 镶块1为空或0时，整条模具数据不参与统计 */
      --AND
      where  NVL(t.insert_1_use_count, 0) > 0
),

/* ============================================================
   第一层：系列汇总
   ============================================================ */
series_summary AS (

    SELECT

        '系列汇总' AS drill_level,

        b.series_name,

        CAST(NULL AS VARCHAR2(100)) AS mold_type,
        CAST(NULL AS VARCHAR2(100)) AS model_code,
        CAST(NULL AS VARCHAR2(100)) AS mold_no,
        CAST(NULL AS VARCHAR2(50)) AS mold_name,

        SUM(b.effective_use_count)
            AS total_use_count,

        SUM(b.effective_design_life)
            AS total_design_life

    FROM base_data b

    GROUP BY
        b.series_name

),


/* ============================================================
   第二层：系列 + 模具类型
   ============================================================ */
type_summary AS (

    SELECT

        '类型汇总' AS drill_level,

        b.series_name,
        b.mold_type,

        CAST(NULL AS VARCHAR2(100)) AS model_code,
        CAST(NULL AS VARCHAR2(100)) AS mold_no,
        CAST(NULL AS VARCHAR2(50)) AS mold_name,

        SUM(b.effective_use_count)
            AS total_use_count,

        SUM(b.effective_design_life)
            AS total_design_life

    FROM base_data b

    GROUP BY
        b.series_name,
        b.mold_type

),


/* ============================================================
   第三层：系列 + 模具类型 + 机型
   ============================================================ */
model_summary AS (

    SELECT

        '机型汇总' AS drill_level,

        b.series_name,
        b.mold_type,
        b.model_code,

        CAST(NULL AS VARCHAR2(100)) AS mold_no,
        CAST(NULL AS VARCHAR2(50)) AS mold_name,

        SUM(b.effective_use_count)
            AS total_use_count,

        SUM(b.effective_design_life)
            AS total_design_life

    FROM base_data b

    GROUP BY
        b.series_name,
        b.mold_type,
        b.model_code

),


/* ============================================================
   第四层：模具明细

   每个模具号直接使用：

     effective_use_count
     /
     effective_design_life

   ============================================================ */
mold_detail AS (

    SELECT

        '模具明细' AS drill_level,

        b.series_name,
        b.mold_type,
        b.model_code,
        b.mold_no,

        '镶块汇总' AS mold_name,

        SUM(b.effective_use_count)
            AS total_use_count,

        SUM(b.effective_design_life)
            AS total_design_life

    FROM base_data b

    GROUP BY
        b.series_name,
        b.mold_type,
        b.model_code,
        b.mold_no

),


/* ============================================================
   合并所有层级
   ============================================================ */
raw_result AS (

    SELECT

        r.drill_level,
        r.series_name,
        r.mold_type,
        r.model_code,
        r.mold_no,
        r.mold_name,

        r.total_use_count,
        r.total_design_life,


        /* =============================
           利用率
           ============================= */
        CASE

            WHEN r.total_design_life <= 0
                THEN NULL

            ELSE
                ROUND(
                    (
                        r.total_use_count
                        /
                        r.total_design_life
                    ) * 100,
                    2
                )

        END AS utilization_rate_pct,


        /* =============================
           状态
           ============================= */
        CASE

            WHEN r.total_design_life <= 0
                THEN '无标准'

            WHEN (
                r.total_use_count
                /
                r.total_design_life
            ) > 1
                THEN '超100%'

            ELSE
                '未超100%'

        END AS utilization_status


    FROM (

        /* =============================
           系列
           ============================= */
        SELECT
            s.drill_level,
            s.series_name,
            s.mold_type,
            s.model_code,
            s.mold_no,
            s.mold_name,
            s.total_use_count,
            s.total_design_life

        FROM series_summary s


        UNION ALL


        /* =============================
           类型
           ============================= */
        SELECT
            t.drill_level,
            t.series_name,
            t.mold_type,
            t.model_code,
            t.mold_no,
            t.mold_name,
            t.total_use_count,
            t.total_design_life

        FROM type_summary t


        UNION ALL


        /* =============================
           机型
           ============================= */
        SELECT
            m.drill_level,
            m.series_name,
            m.mold_type,
            m.model_code,
            m.mold_no,
            m.mold_name,
            m.total_use_count,
            m.total_design_life

        FROM model_summary m


        UNION ALL


        /* =============================
           模具明细
           ============================= */
        SELECT
            d.drill_level,
            d.series_name,
            d.mold_type,
            d.model_code,
            d.mold_no,
            d.mold_name,
            d.total_use_count,
            d.total_design_life

        FROM mold_detail d

    ) r

),

/* ============================================================
   超100%拆分

   所有层级统一处理，包括模具明细：

   <= 100%
     → 单行输出

   > 100%
     → 拆分为两行：
         第一行：100%
         第二行：超出100%的部分
   ============================================================ */
split_result AS (

    /* ========================================================
       利用率 <= 100%
       或无设计寿命标准
       ======================================================== */
    SELECT
        rr.drill_level,
        rr.series_name,
        rr.mold_type,
        rr.model_code,
        rr.mold_no,
        rr.mold_name,

        rr.total_use_count,
        rr.total_design_life,

        rr.utilization_rate_pct,
        rr.utilization_status,

        rr.utilization_rate_pct
            AS total_utilization_rate_pct,

        1 AS split_seq

    FROM raw_result rr

    WHERE rr.utilization_rate_pct IS NULL
       OR rr.utilization_rate_pct <= 100


    UNION ALL


    /* ========================================================
       利用率 > 100%

       第一段固定输出 100%
       ======================================================== */
    SELECT
        rr.drill_level,
        rr.series_name,
        rr.mold_type,
        rr.model_code,
        rr.mold_no,
        rr.mold_name,

        rr.total_use_count,
        rr.total_design_life,

        100
            AS utilization_rate_pct,

        '超100%'
            AS utilization_status,

        rr.utilization_rate_pct
            AS total_utilization_rate_pct,

        1
            AS split_seq

    FROM raw_result rr

    WHERE rr.utilization_rate_pct > 100


    UNION ALL


    /* ========================================================
       利用率 > 100%

       第二段输出超出100%的部分
       ======================================================== */
    SELECT
        rr.drill_level,
        rr.series_name,
        rr.mold_type,
        rr.model_code,
        rr.mold_no,
        rr.mold_name,

        rr.total_use_count,
        rr.total_design_life,

        ROUND(
            rr.utilization_rate_pct - 100,
            2
        )
            AS utilization_rate_pct,

        '超100%拆分'
            AS utilization_status,

        rr.utilization_rate_pct
            AS total_utilization_rate_pct,

        2
            AS split_seq

    FROM raw_result rr

    WHERE rr.utilization_rate_pct > 100

)


/* ============================================================
   最终输出
   ============================================================ */
SELECT

    sr.drill_level
        AS drill_level,

    sr.series_name
        AS series_name,

    sr.mold_type
        AS mold_type,

    sr.model_code
        AS model_code,

    sr.mold_no
        AS mold_no,

    sr.mold_name
        AS mold_name,

    sr.total_use_count
        AS total_use_count,

    sr.total_design_life
        AS total_design_life,

    sr.utilization_rate_pct
        AS utilization_rate_pct,

    sr.utilization_status
        AS utilization_status,

    sr.total_utilization_rate_pct
        AS total_utilization_rate_pct


FROM split_result sr


ORDER BY

    CASE sr.drill_level

        WHEN '系列汇总'
            THEN 1

        WHEN '类型汇总'
            THEN 2

        WHEN '机型汇总'
            THEN 3

        WHEN '模具明细'
            THEN 4

        ELSE 99

    END,

    NVL(sr.series_name, ' '),

    NVL(sr.mold_type, ' '),

    NVL(sr.model_code, ' '),

    sr.mold_no,

    sr.mold_name,

    sr.split_seq;

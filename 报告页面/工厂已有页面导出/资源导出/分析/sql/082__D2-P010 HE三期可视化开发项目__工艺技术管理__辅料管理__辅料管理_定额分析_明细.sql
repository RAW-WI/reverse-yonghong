-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/辅料管理/辅料管理_定额分析_明细
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/新动力 (MySQL)
-- assetId: d4fa74f0-e43a-4fcd-bbf1-49d8ba9f9171
-- params: 
-- tables: YONGHONG.QOS_AUXILIARY_MATERIAL_QUOTA_ANALYSIS, YONGHONG.QOS_AUXILIARY_MATERIAL_QUOTA_ANALYSIS_REMARK

-- ============================================================
-- 永洪数据集（Oracle）— 辅料定额分析 车间超差率统计 · 宽表
-- 目标表：YONGHONG.QOS_AUXILIARY_MATERIAL_QUOTA_ANALYSIS
-- 备注表：YONGHONG.QOS_AUXILIARY_MATERIAL_QUOTA_ANALYSIS_REMARK（宽表，按车间 1:1）
-- 用途：透视成源图布局，用于**逐格核对与明细表展示**
--    31 列 = 序号、车间、YTD（满足分析条件数/超差数/超差率）、1月…12月（共 17 列）
--           + REMARK_ID（备注表主键）+ 13 个备注列（REMARK_YTD、REMARK_M01…REMARK_M12）
--    月度列还原源图的「超差数/满足分析条件数」分数文本
-- ------------------------------------------------------------
-- 与长表的分工：
--   长表给交叉表用（要跨列展开、要算合计），宽表给明细表用（一行一个车间，
--   和截图逐格对齐，10 个车间 + 总体共 11 行）。
--
-- 列顺序说明：
--   前 17 列保持原样，**与源图逐格对齐**，方便核对；
--   备注相关列（REMARK_ID + 13 个 REMARK_*）追加在最后，不插进月度列中间，
--   免得打乱与源图的对照关系。
--
-- REMARK_ID 是备注表 QOS_AUXILIARY_MATERIAL_QUOTA_ANALYSIS_REMARK 的自增主键
--   （即 REMARK.ID），一个车间一个值。备注表按需求**没建唯一键**，
--   所以这个 ID 是定位备注行的唯一依据 —— 页面上要回写/修改某个车间的备注，
--   得靠它，不要拿 WORKSHOP_NAME 当主键用。
--   该车间还没有备注行时 REMARK_ID 为 NULL（本次初始化已为 11 个车间各建一行，
--   正常情况下 11 行都有值）。
--
-- 备注列怎么来的：
--   备注表本身就是宽表（一行一车间 × 13 个备注列），所以这里按 WORKSHOP_NAME
--   1:1 LEFT JOIN 即可，不做透视。本查询每列都在 MAX(...) 里，
--   万一备注表某个车间写了两行，重复行会被聚合折叠，**行数与指标值都不受影响**。
--   （长表数据集不做聚合，所以那边改用标量子查询取值，见对应文件。）
--
-- 月度列是文本（如 '2/5'），源图 9月-12月 与铸造六 1月-6月 为空白即 NULL；
-- 数值计算请一律走长表或月度的两个数值列，不要在文本列上做聚合。
-- 备注列同样是文本，只能展示，不能参与计算。
--
-- 注意：永洪取元数据时会拼接 LIMIT 1，本 SQL 末尾**不能带分号**，
--       最后一行也不能是注释，否则报 Syntax error 130000218。
-- ============================================================

SELECT
    t.SEQ_NO                                                        AS SEQ_NO,
    t.WORKSHOP_NAME                                                 AS WORKSHOP_NAME,
    MAX(CASE WHEN t.PERIOD_NAME = 'YTD' THEN t.ANALYSIS_QTY END)    AS YTD_ANALYSIS_QTY,
    MAX(CASE WHEN t.PERIOD_NAME = 'YTD' THEN t.OVER_TOLERANCE_QTY END) AS YTD_OVER_TOLERANCE_QTY,
    MAX(CASE WHEN t.PERIOD_NAME = 'YTD' THEN t.OVER_TOLERANCE_RATE END) AS YTD_OVER_TOLERANCE_RATE,
    MAX(CASE WHEN t.PERIOD_NAME = '1月' AND t.ANALYSIS_QTY IS NOT NULL
             THEN TO_CHAR(t.OVER_TOLERANCE_QTY) || '/' || TO_CHAR(t.ANALYSIS_QTY) END) AS M01_MONTH,
    MAX(CASE WHEN t.PERIOD_NAME = '2月' AND t.ANALYSIS_QTY IS NOT NULL
             THEN TO_CHAR(t.OVER_TOLERANCE_QTY) || '/' || TO_CHAR(t.ANALYSIS_QTY) END) AS M02_MONTH,
    MAX(CASE WHEN t.PERIOD_NAME = '3月' AND t.ANALYSIS_QTY IS NOT NULL
             THEN TO_CHAR(t.OVER_TOLERANCE_QTY) || '/' || TO_CHAR(t.ANALYSIS_QTY) END) AS M03_MONTH,
    MAX(CASE WHEN t.PERIOD_NAME = '4月' AND t.ANALYSIS_QTY IS NOT NULL
             THEN TO_CHAR(t.OVER_TOLERANCE_QTY) || '/' || TO_CHAR(t.ANALYSIS_QTY) END) AS M04_MONTH,
    MAX(CASE WHEN t.PERIOD_NAME = '5月' AND t.ANALYSIS_QTY IS NOT NULL
             THEN TO_CHAR(t.OVER_TOLERANCE_QTY) || '/' || TO_CHAR(t.ANALYSIS_QTY) END) AS M05_MONTH,
    MAX(CASE WHEN t.PERIOD_NAME = '6月' AND t.ANALYSIS_QTY IS NOT NULL
             THEN TO_CHAR(t.OVER_TOLERANCE_QTY) || '/' || TO_CHAR(t.ANALYSIS_QTY) END) AS M06_MONTH,
    MAX(CASE WHEN t.PERIOD_NAME = '7月' AND t.ANALYSIS_QTY IS NOT NULL
             THEN TO_CHAR(t.OVER_TOLERANCE_QTY) || '/' || TO_CHAR(t.ANALYSIS_QTY) END) AS M07_MONTH,
    MAX(CASE WHEN t.PERIOD_NAME = '8月' AND t.ANALYSIS_QTY IS NOT NULL
             THEN TO_CHAR(t.OVER_TOLERANCE_QTY) || '/' || TO_CHAR(t.ANALYSIS_QTY) END) AS M08_MONTH,
    MAX(CASE WHEN t.PERIOD_NAME = '9月' AND t.ANALYSIS_QTY IS NOT NULL
             THEN TO_CHAR(t.OVER_TOLERANCE_QTY) || '/' || TO_CHAR(t.ANALYSIS_QTY) END) AS M09_MONTH,
    MAX(CASE WHEN t.PERIOD_NAME = '10月' AND t.ANALYSIS_QTY IS NOT NULL
             THEN TO_CHAR(t.OVER_TOLERANCE_QTY) || '/' || TO_CHAR(t.ANALYSIS_QTY) END) AS M10_MONTH,
    MAX(CASE WHEN t.PERIOD_NAME = '11月' AND t.ANALYSIS_QTY IS NOT NULL
             THEN TO_CHAR(t.OVER_TOLERANCE_QTY) || '/' || TO_CHAR(t.ANALYSIS_QTY) END) AS M11_MONTH,
    MAX(CASE WHEN t.PERIOD_NAME = '12月' AND t.ANALYSIS_QTY IS NOT NULL
             THEN TO_CHAR(t.OVER_TOLERANCE_QTY) || '/' || TO_CHAR(t.ANALYSIS_QTY) END) AS M12_MONTH,
    MAX(r.ID)                                                       AS REMARK_ID,
    MAX(r.REMARK_YTD)                                               AS REMARK_YTD,
    MAX(r.REMARK_M01)                                               AS REMARK_M01,
    MAX(r.REMARK_M02)                                               AS REMARK_M02,
    MAX(r.REMARK_M03)                                               AS REMARK_M03,
    MAX(r.REMARK_M04)                                               AS REMARK_M04,
    MAX(r.REMARK_M05)                                               AS REMARK_M05,
    MAX(r.REMARK_M06)                                               AS REMARK_M06,
    MAX(r.REMARK_M07)                                               AS REMARK_M07,
    MAX(r.REMARK_M08)                                               AS REMARK_M08,
    MAX(r.REMARK_M09)                                               AS REMARK_M09,
    MAX(r.REMARK_M10)                                               AS REMARK_M10,
    MAX(r.REMARK_M11)                                               AS REMARK_M11,
    MAX(r.REMARK_M12)                                               AS REMARK_M12
FROM YONGHONG.QOS_AUXILIARY_MATERIAL_QUOTA_ANALYSIS t
LEFT JOIN YONGHONG.QOS_AUXILIARY_MATERIAL_QUOTA_ANALYSIS_REMARK r
       ON r.WORKSHOP_NAME = t.WORKSHOP_NAME
GROUP BY t.SEQ_NO, t.WORKSHOP_NAME
ORDER BY t.SEQ_NO

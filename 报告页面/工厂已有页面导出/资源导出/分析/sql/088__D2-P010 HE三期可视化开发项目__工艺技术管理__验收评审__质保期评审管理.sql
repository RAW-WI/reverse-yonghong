-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/验收评审/质保期评审管理
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: 0410ebf9-968d-45e2-a20f-89e4a64be718
-- params: 统计类别
-- tables: YONGHONG.QOS_FM_WARRANTY_PERIOD_REVIEW

WITH BASE_DATA AS (
    SELECT
        T.*,

        /* 终验收评审预警日期：数据库有值直接使用；为空 = LS_PROJECT_NODE + 12个月 */
        NVL(
            T.FINAL_ACCEPTANCE_REVIEW_WARNING_DATE,
            CASE
                WHEN T.LS_PROJECT_NODE IS NOT NULL
                THEN ADD_MONTHS(T.LS_PROJECT_NODE, 12)
            END
        ) AS FINAL_ACCEPTANCE_WARNING_DATE_CALC,

        /* 质保期评审预警日期：数据库有值直接使用；为空 = WARRANTY_END_DATE + 6个月 */
        NVL(
            T.WARRANTY_REVIEW_WARNING_DATE,
            CASE
                WHEN T.WARRANTY_END_DATE IS NOT NULL
                THEN ADD_MONTHS(T.WARRANTY_END_DATE, 6)
            END
        ) AS WARRANTY_WARNING_DATE_CALC

    FROM YONGHONG.QOS_FM_WARRANTY_PERIOD_REVIEW T
),
STATUS_DATA AS (
    SELECT
        BASE_DATA.*,

        /* 终验收评审状态 G=已完成 B=未到期 Y=推进中 R=超期 */
        CASE
            WHEN FINAL_ACCEPTANCE_REVIEW_STATUS IS NOT NULL THEN FINAL_ACCEPTANCE_REVIEW_STATUS
            WHEN FINAL_ACCEPTANCE_REVIEW_DATE IS NOT NULL THEN 'G'
            WHEN LS_PROJECT_NODE IS NULL THEN NULL
            WHEN TRUNC(SYSDATE) <= TRUNC(ADD_MONTHS(LS_PROJECT_NODE, 6))  THEN 'B'
            WHEN TRUNC(SYSDATE) <= TRUNC(ADD_MONTHS(LS_PROJECT_NODE, 12)) THEN 'Y'
            ELSE 'R'
        END AS "终验收评审状态",

        /* 质保期评审状态 G=已完成 B=未到期 Y=推进中 R=超期 */
        CASE
            WHEN WARRANTY_REVIEW_STATUS IS NOT NULL THEN WARRANTY_REVIEW_STATUS
            WHEN WARRANTY_REVIEW_DATE IS NOT NULL THEN 'G'
            WHEN WARRANTY_END_DATE IS NULL THEN NULL
            WHEN TRUNC(SYSDATE) <= TRUNC(WARRANTY_END_DATE) THEN 'B'
            WHEN TRUNC(SYSDATE) <= TRUNC(ADD_MONTHS(WARRANTY_END_DATE, 6)) THEN 'Y'
            ELSE 'R'
        END AS "质保期评审状态"

    FROM BASE_DATA
)
SELECT
    ID,
    SEQ_NO,
    PROJECT_NAME,
    PLATE,
    CONTRACT_SIGN_DATE,
    PROJECT_CONTENT,
    CONTRACT_NAME,
    CONTRACT_NO,
    CONSTRUCTION_UNIT,

    LS_PROJECT_NODE,
    FINAL_ACCEPTANCE_REVIEW_DATE,
    FINAL_ACCEPTANCE_DATE,
    WARRANTY_END_DATE,
    WARRANTY_REVIEW_DATE,

    LEAD_DEPARTMENT,
    LEAD_SUPERVISOR,

    FINAL_ACCEPTANCE_WARNING_DATE_CALC AS FINAL_ACCEPTANCE_REVIEW_WARNING_DATE,
    WARRANTY_WARNING_DATE_CALC         AS WARRANTY_REVIEW_WARNING_DATE,

    "终验收评审状态",
    "质保期评审状态",

    /* 评审状态（中文文案）：按统计类别参数映射为独立字段 */
    <统计类别>
    CASE
        WHEN ?{统计类别} = 1
            THEN CASE "质保期评审状态"
                    WHEN 'G' THEN '已完成'
                    WHEN 'B' THEN '未到期'
                    WHEN 'Y' THEN '推进中'
                    WHEN 'R' THEN '超期'
                 END
        WHEN ?{统计类别} = 2
            THEN CASE "终验收评审状态"
                    WHEN 'G' THEN '已完成'
                    WHEN 'B' THEN '未到期'
                    WHEN 'Y' THEN '推进中'
                    WHEN 'R' THEN '超期'
                 END
        ELSE NULL
    END AS "状态",
    </统计类别>

    PROJECT_PROGRESS_DESC,

    CREATE_TIME,
    UPDATE_TIME,
    CREATE_BY,
    UPDATE_BY

FROM STATUS_DATA;

-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/验收评审/质保期评审管理_计算
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: 36f4f023-331a-4609-9a24-4893e0c729bf
-- params: 
-- tables: YONGHONG.QOS_FM_WARRANTY_PERIOD_REVIEW

WITH BASE_DATA AS (
    SELECT
        T.*,

        /* 终验收评审预警日期：
           数据库有值直接使用；
           数据库为空时 = LS_PROJECT_NODE + 12个月 */
        NVL(
            T.FINAL_ACCEPTANCE_REVIEW_WARNING_DATE,
            CASE
                WHEN T.LS_PROJECT_NODE IS NOT NULL
                THEN ADD_MONTHS(T.LS_PROJECT_NODE, 12)
            END
        ) AS FINAL_ACCEPTANCE_WARNING_DATE_CALC,

        /* 质保期评审预警日期：
           数据库有值直接使用；
           数据库为空时 = WARRANTY_END_DATE + 6个月 */
        NVL(
            T.WARRANTY_REVIEW_WARNING_DATE,
            CASE
                WHEN T.WARRANTY_END_DATE IS NOT NULL
                THEN ADD_MONTHS(T.WARRANTY_END_DATE, 6)
            END
        ) AS WARRANTY_WARNING_DATE_CALC

    FROM YONGHONG.QOS_FM_WARRANTY_PERIOD_REVIEW T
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

    /* 终验收评审预警日期 */
    FINAL_ACCEPTANCE_WARNING_DATE_CALC
        AS FINAL_ACCEPTANCE_REVIEW_WARNING_DATE,

    /* 质保期评审预警日期 */
    WARRANTY_WARNING_DATE_CALC
        AS WARRANTY_REVIEW_WARNING_DATE,

    /* 
       终验收评审状态
       G = 已完成
       B = 未到期
       Y = 推进中
       R = 超期
    */
    CASE
        /* 数据库有值时直接使用 */
        WHEN FINAL_ACCEPTANCE_REVIEW_STATUS IS NOT NULL
            THEN FINAL_ACCEPTANCE_REVIEW_STATUS

        /* 已填写终验收评审时间 */
        WHEN FINAL_ACCEPTANCE_REVIEW_DATE IS NOT NULL
            THEN 'G'

        /* 无 LS 项目节点，无法计算 */
        WHEN LS_PROJECT_NODE IS NULL
            THEN NULL

        /* LS + 6个月以内 */
        WHEN TRUNC(SYSDATE) <= TRUNC(ADD_MONTHS(LS_PROJECT_NODE, 6))
            THEN 'B'

        /* LS + 6个月 ～ LS + 12个月 */
        WHEN TRUNC(SYSDATE) <= TRUNC(ADD_MONTHS(LS_PROJECT_NODE, 12))
            THEN 'Y'

        /* LS + 12个月以后 */
        ELSE 'R'
    END AS FINAL_ACCEPTANCE_REVIEW_STATUS,
    /* 
       终验收评审状态
       G = 已完成
       B = 未到期
       Y = 推进中
       R = 超期
    */

        CASE
        /* 数据库有值时直接使用 */
        WHEN FINAL_ACCEPTANCE_REVIEW_STATUS = 'G'
            THEN '已完成'
        WHEN FINAL_ACCEPTANCE_REVIEW_STATUS = 'R'
            THEN '超期'
        WHEN FINAL_ACCEPTANCE_REVIEW_STATUS = 'B'
            THEN '未到期'
        WHEN FINAL_ACCEPTANCE_REVIEW_STATUS = 'Y'
            THEN '推进中'
        ELSE '超期'
    END AS FINAL_ACCEPTANCE_REVIEW_STATUS_ZH,
    /*
       质保期评审状态
       G = 已完成
       B = 未到期
       Y = 推进中
       R = 超期
    */
    CASE
        /* 数据库有值时直接使用 */
        WHEN WARRANTY_REVIEW_STATUS IS NOT NULL
            THEN WARRANTY_REVIEW_STATUS

        /* 已填写质保期评审时间 */
        WHEN WARRANTY_REVIEW_DATE IS NOT NULL
            THEN 'G'

        /* 无质保截止日期，无法计算 */
        WHEN WARRANTY_END_DATE IS NULL
            THEN NULL

        /* 质保截止日期之前 */
        WHEN TRUNC(SYSDATE) <= TRUNC(WARRANTY_END_DATE)
            THEN 'B'

        /* 质保截止日期 ～ 质保截止日期 + 6个月 */
        WHEN TRUNC(SYSDATE) <= TRUNC(ADD_MONTHS(WARRANTY_END_DATE, 6))
            THEN 'Y'

        /* 质保截止日期 + 6个月以后 */
        ELSE 'R'
    END AS WARRANTY_REVIEW_STATUS,
    
        /*
       质保期评审状态
       G = 已完成
       B = 未到期
       Y = 推进中
       R = 超期
    */
        CASE
        /* 数据库有值时直接使用 */
        WHEN WARRANTY_REVIEW_STATUS = 'G'
            THEN '已完成'
        WHEN WARRANTY_REVIEW_STATUS = 'R'
            THEN '超期'
        WHEN WARRANTY_REVIEW_STATUS = 'B'
            THEN '未到期'
        WHEN WARRANTY_REVIEW_STATUS = 'Y'
            THEN '推进中'


        /* 质保截止日期 + 6个月以后 */
        ELSE '超期'
    END AS WARRANTY_REVIEW_STATUS_ZH,

    PROJECT_PROGRESS_DESC,

    CREATE_TIME,
    UPDATE_TIME,
--    ADD_TIME,
    CREATE_BY,
    UPDATE_BY

FROM BASE_DATA;

-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/模具管理/型芯管理/业务成本/业务成本-行转列
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: 210aa8af-d0e0-4397-b358-d5bbc5f721f7
-- params: 
-- tables: YONGHONG.QOS_MOLD_CORE_BUSINESS_INPOT

SELECT
    u.*
FROM (
    SELECT *
    FROM YONGHONG.QOS_MOLD_CORE_BUSINESS_INPOT t
    WHERE t.RECORD_PERIOD IS NOT NULL
      AND TO_DATE(t.RECORD_PERIOD || '-01', 'YYYY-MM-DD')
          <= ADD_MONTHS(TRUNC(SYSDATE, 'MM'), -3)
)
UNPIVOT INCLUDE NULLS
(
    UNIT_COST_VALUE
    FOR UNIT_COST_TYPE IN
    (
        INSPECTION_UNIT_COST  AS '点检单台',
        REPAIR_UNIT_COST      AS '维修单台',
        MAINTENANCE_UNIT_COST AS '维护单台'
    )
) u
ORDER BY
    u.RECORD_PERIOD,
    u.ID,
    CASE u.UNIT_COST_TYPE
        WHEN '点检单台' THEN 1
        WHEN '维修单台' THEN 2
        WHEN '维护单台' THEN 3
        ELSE 99
    END;

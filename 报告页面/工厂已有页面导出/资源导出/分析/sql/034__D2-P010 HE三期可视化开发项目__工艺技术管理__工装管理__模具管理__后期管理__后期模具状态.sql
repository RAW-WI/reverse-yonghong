-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/工装管理/模具管理/后期管理/后期模具状态
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: ae9c53d3-21be-40a5-aa2e-d84627882095
-- params: 
-- tables: YONGHONG.QOS_TOOLING_DIE_POST_SAVING

SELECT sum(1),STATUS as  POST_STATUS from YONGHONG.QOS_TOOLING_DIE_POST_SAVING group BY STATUS

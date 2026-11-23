-- asset: Query-16897-D2-按项目/D2-P010 HE三期可视化开发项目/工艺技术管理/产能规划/产线/机型分布/新能源/新能源机型分布明细_new
-- connection: Query-16903-___CONNECTION___/S2-按项目/S2-P010 HE三期可视化开发项目/新动力/永洪填报 (Oracle)
-- assetId: cdb85c01-3e8f-4111-bff0-8e37a8d247dc
-- params: 
-- tables: yonghong.qos_bi_nev_model_line_distribution_inpot

select 
id,
type_name,
product_name,
workshop_name,
line_name,  
case
    when status_name = '量产' then '√'
    when status_name = '需要改造/恢复' then 'O'
    when status_name = '不具备能力' then '×'
    else '×'
end as status_name,
remark,
create_time,
update_time
from yonghong.qos_bi_nev_model_line_distribution_inpot

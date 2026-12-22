from langgraph.runtime import Runtime

from app.agent.context import DataAgentContext
from app.core.log import logger

from app.agent.state import DataAgentState, TableInfoState, MetricInfoState, ColumnInfoState
from app.models.column_info_mysql import ColumnInfoMySQL
from app.models.table_info_mysql import TableInfoMySQL


async def merge_retrieved_info(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    writer = runtime.stream_writer
    writer({"type": "progress", "step": "合并召回信息", "status": "running"})

    # 已召回信息
    retrieved_columns = state["retrieved_columns"]
    retrieved_values = state["retrieved_values"]
    retrieved_metrics = state["retrieved_metrics"]

    # 获取所需依赖
    meta_mysql_repository = runtime.context["meta_mysql_repository"]

    # 想办法合并数据整理成table_infos
    # 合并表格信息
    table_infos: list[TableInfoState] = []

    retrieved_columns_map: dict[str, ColumnInfoMySQL] = {retrieved_column.id: retrieved_column for retrieved_column
                                                    in retrieved_columns}

    # 将指标信息的相关字段加入字段信息列表
    for retrieved_metric in retrieved_metrics:
        # relevant_columns 是 MySQL 的 JSON 列，可能为 None
        for relevant_column in (retrieved_metric.relevant_columns or []):
            if relevant_column not in retrieved_columns_map:
                column_info = await meta_mysql_repository.get_column_info_by_id(relevant_column)
                # 元数据里查不到就跳过，避免 None 流进后面的按表分组
                if column_info is not None:
                    retrieved_columns_map[relevant_column] = column_info

    # 将字段取值合并到字段信息列表
    for retrieved_value in retrieved_values:
        column_id = retrieved_value.column_id
        column_value = retrieved_value.value
        #
        if column_id not in retrieved_columns_map:
            column_info = await meta_mysql_repository.get_column_info_by_id(column_id)
            if column_info is None:
                continue
            retrieved_columns_map[column_id] = column_info
        column_info = retrieved_columns_map[column_id]
        # examples 也是可空 JSON 列，None 不能直接 append
        if column_info.examples is None:
            column_info.examples = []
        if column_value not in column_info.examples:
            column_info.examples.append(column_value)

    # 按照字段所属的表id进行分组，得到table_id->columns映射
    table_to_columns_map: dict[str, list[ColumnInfoMySQL]] = {}
    for column in retrieved_columns_map.values():
        table_id = column.table_id
        if table_id not in table_to_columns_map:
            table_to_columns_map[table_id] = []
        table_to_columns_map[table_id].append(column)

    # 显式的添加每个表的主外键
    for table_id in table_to_columns_map.keys():
        # 查询主外键字段
        key_columns: list[ColumnInfoMySQL] = await meta_mysql_repository.get_key_columns_by_table_id(table_id)

        # 当前表已有的所有列的ID
        column_ids = [column.id for column in table_to_columns_map[table_id]]

        for key_column in key_columns:
            if key_column.id not in column_ids:
                table_to_columns_map[table_id].append(key_column)

    # 将table_id->columns映射 转换为 list[TableInfoState]
    for table_id, columns in table_to_columns_map.items():
        table: TableInfoMySQL = await  meta_mysql_repository.get_table_info_by_id(table_id)
        if table is None:
            logger.warning(f"元数据里没有表 {table_id}，已跳过")
            continue
        columns = [
            ColumnInfoState(name=column.name, type=column.type, role=column.role, examples=column.examples,
                            description=column.description, alias=column.alias)
            for column in columns]
        table_info_state = TableInfoState(name=table.name,
                                          role=table.role,
                                          description=table.description,
                                          columns=columns)
        table_infos.append(table_info_state)

    # 处理指标信息
    metric_infos: list[MetricInfoState] = [
        MetricInfoState(name=metric_info.name, description=metric_info.description,
                        relevant_columns=metric_info.relevant_columns, alias=metric_info.alias)
        for metric_info in retrieved_metrics]

    writer({"type": "progress", "step": "合并召回信息", "status": "success"})
    logger.info(
        f"合并召回信息: 表信息-{[table_info['name'] for table_info in table_infos]},指标信息-{[metric_info['name'] for metric_info in metric_infos]}")

    return {"table_infos": table_infos, "metric_infos": metric_infos}
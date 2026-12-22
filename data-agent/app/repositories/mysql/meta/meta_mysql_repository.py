from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.column_info_mysql import ColumnInfoMySQL
from app.models.column_metric_mysql import ColumnMetricMySQL
from app.models.metric_info_mysql import MetricInfoMySQL
from app.models.table_info_mysql import TableInfoMySQL


class MetaMysqlRepository:
    def __init__(self,session:AsyncSession):
        self.session = session

    async def save_table_infos(self,tables:list[TableInfoMySQL]):
        self.session.add_all(tables)

    async def save_column_infos(self,columns:list[ColumnInfoMySQL]):
        self.session.add_all(columns)


    async def save_metric_infos(self, metric_infos: list[MetricInfoMySQL]):
        self.session.add_all(metric_infos)

    async def save_column_metrics(self, column_metrics: list[ColumnMetricMySQL]):
        self.session.add_all(column_metrics)

    async def get_column_info_by_id(self, column_id: str) -> ColumnInfoMySQL | None:
        result: ColumnInfoMySQL | None = await self.session.get(ColumnInfoMySQL, column_id)
        return result

    async def get_table_info_by_id(self, table_id: str) -> TableInfoMySQL | None:
        result: TableInfoMySQL | None = await self.session.get(TableInfoMySQL, table_id)
        return result

    async def get_key_columns_by_table_id(self, table_id: str) -> list[ColumnInfoMySQL]:
        sql = """
            select * 
            from column_info 
            where table_id = :table_id 
            and role in ('primary_key', 'foreign_key')
        """
        result = await self.session.execute(text(sql), {"table_id": table_id})
        return result.fetchall()


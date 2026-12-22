from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class DwMysqlRepository:
    def __init__(self,session:AsyncSession):
        self.session = session

    # 根据表名查询该表下面有哪些字段
    async def get_column_types(self,table_name:str)->dict[str,str]:
        sql = f"show columns from {table_name}"
        result = await self.session.execute(text(sql))
        return {row.Field:row.Type for row in result.fetchall()}
        # return [{row对象，}]
        # return {"id":"varchar(255)","name":"varchar(255)","price":"float"}

    async def get_column_values(self, table_name: str, column_name: str) -> list[str]:
        sql = f"select distinct {column_name} from {table_name} limit 100"
        result = await self.session.execute(text(sql))
        return result.scalars().fetchall()
    async def get_all_column_values(self,table_name:str,column_name:str)->list[str]:
        sql = f"select distinct {column_name} from {table_name}"
        result = await self.session.execute(text(sql))
        return result.scalars().fetchall()

    async def get_db_info(self):
        #版本信息
        result = await self.session.execute(text("select version()"))
        version=result.scalar()
        # 数据库信息 mysql,postgresql,oracle,sqlserver
        dialect = self.session.get_bind().dialect.name
        return {"version":version,"dialect":dialect}

    async def validate_sql(self, sql):
        await self.session.execute(text(f"explain {sql}"))

    async def execute_sql(self, sql):
        result = await self.session.execute(text(sql))
        return [dict(row) for row in result.mappings().fetchall()]

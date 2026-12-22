import uuid
from pathlib import Path

from app.clients.embedding_client_manager import EmbeddingClientManager
from app.clients.es_client_manager import ESClientManager
from app.clients.mysql_client_manager import MysqlClientManager
from app.clients.qdrant_client_manager import QdrantClientManager
from app.conf.app_config import app_config
from app.conf.config_loader import load_config
from app.conf.meta_config import MetaConfig
from app.core.log import logger
from app.entities.ValueInfo import ValueInfo
from app.models.column_info_mysql import ColumnInfoMySQL
from app.models.column_metric_mysql import ColumnMetricMySQL
from app.models.metric_info_mysql import MetricInfoMySQL
from app.models.table_info_mysql import TableInfoMySQL
from app.repositories.es.value_es_repository import ValueESRepository
from app.repositories.mysql.dw.DwMysqlRepository import DwMysqlRepository
from app.repositories.mysql.meta.meta_mysql_repository import MetaMysqlRepository
from app.repositories.qdrant.column_qdrant_repsitory import ColumnQdrantRepository
from app.repositories.qdrant.metric_qdrant_repository import MetricQdrantRepository


class MetaKnowledgeService:
    def __init__(self, config:Path):
        self.config_path = config
        self.dw_mysql_repository:DwMysqlRepository = None
        self.meta_mysql_repository:MetaMysqlRepository = None
        self.dw_mysql_client_manager:MysqlClientManager = None
        self.meta_mysql_client_manager:MysqlClientManager = None
        self.column_qdrant_repository:ColumnQdrantRepository = None
        self.qdrant_client_manager:QdrantClientManager = None
        self.embedingManager:EmbeddingClientManager = None
        self.es_client_manager:ESClientManager = None

    def init(self):
        self.dw_mysql_client_manager = MysqlClientManager(app_config.db_dw)
        self.meta_mysql_client_manager = MysqlClientManager(app_config.db_meta)
        self.qdrant_client_manager = QdrantClientManager(app_config.qdrant)
        self.embedingManager = EmbeddingClientManager(app_config.embedding)
        self.es_client_manager = ESClientManager(app_config.es)
        self.embedingManager.init()
        self.es_client_manager.init()
        self.dw_mysql_client_manager.init()
        self.meta_mysql_client_manager.init()
        self.qdrant_client_manager.init()
        self.dw_mysql_repository = DwMysqlRepository(self.dw_mysql_client_manager.session_factory())
        self.meta_mysql_repository = MetaMysqlRepository(self.meta_mysql_client_manager.session_factory())
        self.column_qdrant_repository = ColumnQdrantRepository(self.qdrant_client_manager.client)
        self.value_es_repository = ValueESRepository(self.es_client_manager.client)
        self.metric_qdrant_repository = MetricQdrantRepository(self.qdrant_client_manager.client)

    async def _save_tables_columns_to_meta_db(self,meta_config:MetaConfig):

        tables = []
        columns = []
        for table in meta_config.tables:
            # 把table信息封装到model里面，调用保存方法
            table_info = TableInfoMySQL(
                id=table.name,
                name=table.name,
                role=table.role,
                description=table.description
            )
            tables.append(table_info)
            # 获取到了该表里面所有的字段信息，他是一个字典
            column_dict = await self.dw_mysql_repository.get_column_types(table.name)
            for column in table.columns:
                column_values = await self.dw_mysql_repository.get_column_values(table.name, column.name)
                column_info = ColumnInfoMySQL(
                    id=f"{table.name}.{column.name}",
                    name=column.name,
                    type=column_dict[column.name],
                    role=column.role,
                    examples=column_values,
                    description=column.description,
                    alias=column.alias,
                    table_id=table.name
                )
                columns.append(column_info)
        # 一次性的把所有table放入到元数据
        await self.meta_mysql_repository.save_table_infos(tables)
        # 一次性把columns放入到元数据
        await self.meta_mysql_repository.save_column_infos(columns)
        await self.meta_mysql_repository.session.commit()
        logger.info("保存表信息到meta库里面")
        return columns

    async def _save_column_to_qdrant(self,columns:list[ColumnInfoMySQL]):

        # 2.2 把数据放入到，qdrant
        # 列名，转换为一个点（id=uuid,vector="",payload=column_info）
        # descriptions 也转换一下
        # alias 也转换一下
        points=[]
        for column in columns:
            points.append(
                {
                    "id": uuid.uuid4(),
                    "embedding_text": column.name,
                    "payload": column.to_dict(),
                }
            )
            points.append(
                {
                    "id": uuid.uuid4(),
                    "embedding_text": column.description,
                    "payload": column.to_dict(),
                }
            )
            for alias in column.alias:
                points.append(
                    {
                        "id": uuid.uuid4(),
                        "embedding_text": alias,
                        "payload": column.to_dict(),
                    }
                )

        # 创建collection
        await self.column_qdrant_repository.ensure_collection()
        # 插入数据
        embeding_texts =[embeding_text for id,embeding_text,_ in points]
        embeding_text_batch_size= app_config.embedding.batch_size
        embedings=[] # 很多的向量，一个向量是一个1024个长度的list
        for i in range(0,len(embeding_texts),embeding_text_batch_size):
            batch_embeding_text = embeding_texts[i:i+embeding_text_batch_size]
            batch_embedings =await self.embedingManager.client.aembed_documents(batch_embeding_text)
            embedings.extend(batch_embedings)
        ids = [point["id"] for point in points]
        payload = [point["payload"] for point in points]
        zipped = list(zip(ids,embedings,payload))
        # 传入dao保存数据，一次处理100条
        await self.column_qdrant_repository.upsert(zipped)

        logger.info("数据插入到qdrant成功！")
    async def _save_value_info_to_es(
            self, meta_config: MetaConfig, column_infos: list[ColumnInfoMySQL]
    ):
        # 取保index存在
        await self.value_es_repository.ensure_index()

        # 获取需要同步取值的列
        column2sync: dict[str, bool] = {}
        for table in meta_config.tables:
            for column in table.columns:
                column2sync[f"{table.name}.{column.name}"] = column.sync

        # 构造ValueInfo列表
        value_infos: list[ValueInfo] = []
        for column_info in column_infos:
            sync = column2sync[column_info.id]
            if sync:
                # 查询这个列的所有取值
                table_name = column_info.table_id
                column_name = column_info.name
                values = await self.dw_mysql_repository.get_all_column_values(
                    table_name, column_name
                )
                current_value_infos = [
                    ValueInfo(
                        id=f"{column_info.id}.{value}",
                        value=value,
                        column_id=column_info.id,
                    )
                    for value in values
                ]
                value_infos.extend(current_value_infos)
        # 批量保存到Elasticsearch
        await self.value_es_repository.index(value_infos)
        logger.info("保存信息到es库成功！")

    async def _save_metrics_to_meta_db(self, meta_config):
        metric_infos: list[MetricInfoMySQL] = []
        column_metrics: list[ColumnMetricMySQL] = []
        for metric in meta_config.metrics:
            # 构造MetricInfo数据
            metric_info = MetricInfoMySQL(
                id=metric.name,
                name=metric.name,
                description=metric.description,
                relevant_columns=metric.relevant_columns,
                alias=metric.alias,
            )
            metric_infos.append(metric_info)

            for relevant_column in metric.relevant_columns:
                # 构造ColumnMetric数据
                column_metric = ColumnMetricMySQL(
                    column_id=relevant_column, metric_id=metric.name
                )
                column_metrics.append(column_metric)
        # 保存到元数据数据库
        async with self.meta_mysql_repository.session.begin():
            await self.meta_mysql_repository.save_metric_infos(metric_infos)
            await self.meta_mysql_repository.save_column_metrics(column_metrics)

        return metric_infos

    async def _save_metric_info_to_qdrant(self, metric_infos: list[MetricInfoMySQL]):
        # 确保collection存在
        await self.metric_qdrant_repository.ensure_collection()

        # 构造待保存的数据
        points: list[dict] = []
        for metric_info in metric_infos:
            points.append(
                {
                    "id": uuid.uuid4(),
                    "embedding_text": metric_info.name,
                    "payload": metric_info.to_dict(),
                }
            )
            points.append(
                {
                    "id": uuid.uuid4(),
                    "embedding_text": metric_info.description,
                    "payload": metric_info.to_dict(),
                }
            )
            for alia in metric_info.alias:
                points.append(
                    {"id": uuid.uuid4(), "embedding_text": alia, "payload": metric_info.to_dict()}
                )

        ids = [point["id"] for point in points]
        embeddings = []
        embedding_texts = [point["embedding_text"] for point in points]
        embedding_batch_size = app_config.embedding.batch_size
        for i in range(0, len(embedding_texts), embedding_batch_size):
            batch_embedding_texts = embedding_texts[i: i + embedding_batch_size]
            batch_embeddings = await self.embedingManager.client.aembed_documents(batch_embedding_texts)
            embeddings.extend(batch_embeddings)
        payloads = [point["payload"] for point in points]

        # 保存数据到qdrant
        await self.metric_qdrant_repository.upsert(ids, embeddings, payloads)

    async def build(self):
        try:
            #1.读配置文件。 metaconfig
            meta_config = load_config(self.config_path,MetaConfig)
            self.init()
            # 2.1处理表的信息，把表的信息插入到元数据
            if meta_config.tables:
                columns = await self._save_tables_columns_to_meta_db(meta_config)
                # 2.2 把数据放入到，qdrant
                await self._save_column_to_qdrant(columns)
                # 2.3 把数据放入到 es
                await self._save_value_info_to_es(meta_config,columns)
            # 3.处理指标信息，元数据  qdrant
            if meta_config.metrics:
                # 3.1 保存指标信息到meta数据库
                metric_infos = await self._save_metrics_to_meta_db(meta_config)
                logger.info("保存指标信息到meta数据库")

                # 3.2 为指标信息建立向量索引
                await self._save_metric_info_to_qdrant(metric_infos)
                logger.info("为指标信息建立向量索引")
        # except Exception as e:
        #     logger.error(e)
        finally:
            await self.meta_mysql_repository.session.close()
            await self.dw_mysql_repository.session.close()
            await self.dw_mysql_client_manager.close()
            await self.meta_mysql_client_manager.close()
            await self.qdrant_client_manager.close()
            await self.es_client_manager.close()

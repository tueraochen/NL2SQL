from qdrant_client.http.models import PointStruct, Distance, VectorParams

from app.conf.app_config import app_config
from app.models.column_info_mysql import ColumnInfoMySQL
from app.core.log import logger

class ColumnQdrantRepository:
    collection_name:str="data_agent_column"
    def __init__(self,client):
        self.client = client
    # 定义一个创建collection的函数,如果存在就不创建了，不存在再创建
    async def ensure_collection(self):
        if not await self.client.collection_exists(self.collection_name):
            await self.client.create_collection(
                self.collection_name,
                vectors_config=VectorParams(
                    size= app_config.qdrant.embedding_size,
                    distance = Distance.COSINE
                )
            )
    #定义一个批量插入的函数
    async def upsert(self,zipped,batch_size:int=100):
        for i in range(0,len(zipped),batch_size):
            batch=zipped[i:i+batch_size]
            batch_points=[PointStruct(id=id,vector=embeding,payload=payload) for id,embeding,payload in batch]
            await self.client.upsert(collection_name=self.collection_name,points = batch_points)

    async def search(self, embedding: list[float], score_threshold: float = 0.2, limit: int = 5) -> list[ColumnInfoMySQL]:
        result = await self.client.query_points(collection_name=self.collection_name,
                                                query=embedding,
                                                score_threshold=score_threshold,
                                                with_payload=True,
                                                limit=limit)

        return [ColumnInfoMySQL(**point.payload) for point in result.points]
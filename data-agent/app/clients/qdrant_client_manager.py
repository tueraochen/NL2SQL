import asyncio
import random
from typing import Optional

from qdrant_client import AsyncQdrantClient, models

from app.conf.app_config import QdrantConfig, app_config

# 管理Qdrant的客户端连接的类，后期需要使用Qdrant的时候都通过这个类去获取连接。
class QdrantClientManager:
    # 定义一个构造方法，把client作为该类的属性
    def __init__(self,qdrant_config:QdrantConfig):
        self.qdrant_conf = qdrant_config
        # 太勤快，懒加载，用连接的时候才把client对象创建出来。
        #self.client=AsyncQdrantClient(host=qdrant_config.host, port=qdrant_config.port)
        self.client = None

    def init(self):
        self.client = AsyncQdrantClient(host=self.qdrant_conf.host, port=self.qdrant_conf.port)

    async def close(self):
        await self.client.close()
qdrantClientManager = QdrantClientManager(app_config.qdrant)
if __name__=="__main__":
    #初始化连接对象
    qdrantClientManager.init()
    client = qdrantClientManager.client
    async def qdrant_health_check(client) -> bool:
        try:
            await client.get_collections()
            return True
        except Exception:
            return False

    async def test():
        try:
            res = await qdrant_health_check(client)
            print(res)
        except Exception:
            await qdrantClientManager.close()

    asyncio.run(test())



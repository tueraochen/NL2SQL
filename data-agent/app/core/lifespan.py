from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.clients import embedding_client_manager, qdrant_client_manager
from app.clients.embedding_client_manager import embedingManager
from app.clients.es_client_manager import es_client_manager
from app.clients.mysql_client_manager import meta_mysql_client_manager, dw_mysql_client_manager
from app.clients.qdrant_client_manager import qdrantClientManager


@asynccontextmanager
async def lifespan(app: FastAPI):
    # FastAPI 应用启动前执行
    embedingManager.init()
    qdrantClientManager.init()
    es_client_manager.init()
    meta_mysql_client_manager.init()
    dw_mysql_client_manager.init()
    yield

    await qdrantClientManager.close()
    await es_client_manager.close()
    await meta_mysql_client_manager.close()
    await dw_mysql_client_manager.close()

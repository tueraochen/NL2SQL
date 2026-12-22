import json
import traceback

from app.agent.context import DataAgentContext
from app.agent.graph import graph
from app.agent.state import DataAgentState
from app.core.log import logger


class QueryService:
    def __init__(self,
                 embedingManager,
                 column_qdrant_repository,
                 metric_qdrant_repository,
                 value_es_repository,
                 meta_mysql_repository,
                 dw_mysql_repository
                 ):
        self.embedingManager = embedingManager
        self.column_qdrant_repository = column_qdrant_repository
        self.metric_qdrant_repository = metric_qdrant_repository
        self.value_es_repository = value_es_repository
        self.meta_mysql_repository = meta_mysql_repository
        self.dw_mysql_repository = dw_mysql_repository

    async def query(self,query:str):
        state = DataAgentState(query=query)
        context = DataAgentContext(
            embedding_client=self.embedingManager,
            column_qdrant_repository=self.column_qdrant_repository ,
            metric_qdrant_repository=self.metric_qdrant_repository,
            value_es_repository=self.value_es_repository,
            meta_mysql_repository=self.meta_mysql_repository,
            dw_mysql_repository=self.dw_mysql_repository
        )
        # 图里任何一个节点抛异常，都要变成一条 error 事件推给前端，
        # 否则响应流已经开始，异常冲出去只会变成断连，前端只能看到一直转圈。
        try:
            async for chunk in graph.astream(input=state,context=context,stream_mode="custom"):
                yield f"data:{json.dumps(chunk,ensure_ascii=False,default=str)}\n\n"
        except Exception as e:
            logger.error(f"智能问数执行失败: {e}\n{traceback.format_exc()}")
            error_event = {"type": "error", "message": f"{type(e).__name__}: {e}"}
            yield f"data:{json.dumps(error_event,ensure_ascii=False)}\n\n"
import asyncio

from fastapi import APIRouter, Depends
from starlette.responses import StreamingResponse

from app.api.dependencies import get_query_service
from app.api.schemas.QuerySchema import QuerySchema
from app.services.query_service import QueryService

query_router = APIRouter(
    prefix="/api",  # 统一接口前缀
    tags=["接受用户提问的相关接口"] # 文档上的分组标签
)

@query_router.post("/query")
async def query(query:QuerySchema,queryService:QueryService=Depends(get_query_service)):
    return StreamingResponse(
        queryService.query(query.query),
        media_type="text/event-stream"
    )
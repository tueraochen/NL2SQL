# 创建出app对象，添加路由分组到app，路由分组单独创建一个文件
from fastapi import FastAPI

from app.api.router.query_router import query_router
from app.core.lifespan import lifespan

app = FastAPI(title="智能问数",description="智能问数的web接口，负责接受用户的自然语言",version="1.0.0",lifespan=lifespan)
app.include_router(query_router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", reload=True)
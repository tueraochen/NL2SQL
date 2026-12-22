from langchain_core.prompts import PromptTemplate, ChatPromptTemplate
from langgraph.runtime import Runtime

from app.agent.keywords_list_output import KeywordsListOutput
from app.agent.llm import llm
from app.core.log import logger
from app.agent.state import DataAgentState
from app.models.column_info_mysql import ColumnInfoMySQL
from app.prompt.prompt_loader import load_prompt


async def recall_column(state: DataAgentState, runtime: Runtime):
    writer = runtime.stream_writer
    writer({"type": "progress", "step": "召回字段", "status": "running"})

    query = state["query"]
    keywords = state["keywords"]
    # 从运行环境中获取嵌入模型和qdrant的dao对象
    embedding_client = runtime.context["embedding_client"]
    column_qdrant_repository = runtime.context["column_qdrant_repository"]

    # 获取提示词模板
    chat_prompt = ChatPromptTemplate.from_messages([
        ("human", load_prompt("extend_keywords_for_column_recall")),
    ])
    # 替换占位符
    prompt_value = chat_prompt.invoke({
        "query": query
    })

    model_with_structure = llm.with_structured_output(KeywordsListOutput)
    response = await model_with_structure.ainvoke(prompt_value)
    keywords = list(set(keywords+response.keywords))
    logger.info(f"召回字段信息扩展关键词：{keywords}")
    # 使用扩展后的关键词召回字段信息
    retrieved_columns_map: dict[str, ColumnInfoMySQL] = {}
    for keyword in keywords:
        embedding = await embedding_client.aembed_query(keyword)
        payloads: list[ColumnInfoMySQL] = await column_qdrant_repository.search(
            embedding
        )
        for payload in payloads:
            column_id = payload.id
            if column_id not in retrieved_columns_map:
                retrieved_columns_map[column_id] = payload

    retrieved_columns = list(retrieved_columns_map.values())

    writer({"type": "progress", "step": "召回字段", "status": "success"})
    logger.info(f"召回字段信息：{list(retrieved_columns_map.keys())}")
    return {"retrieved_columns": retrieved_columns}
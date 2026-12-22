from langchain_core.prompts import ChatPromptTemplate
from langgraph.runtime import Runtime

from app.agent.context import DataAgentContext
from app.agent.keywords_list_output import KeywordsListOutput
from app.agent.llm import llm
from app.agent.state import DataAgentState
from app.models.metric_info_mysql import MetricInfoMySQL
from app.prompt.prompt_loader import load_prompt
from app.core.log import logger

async def recall_metric(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    writer = runtime.stream_writer
    writer({"type": "progress", "step": "召回指标", "status": "running"})

    query = state["query"]
    keywords = state["keywords"]

    embedding_client = runtime.context['embedding_client']
    metric_qdrant_repository = runtime.context['metric_qdrant_repository']

    # 使用LLM扩展关键词
    # 获取提示词模板
    chat_prompt = ChatPromptTemplate.from_messages([
        ("human", load_prompt("extend_keywords_for_metric_recall")),
    ])
    # 替换占位符
    prompt_value = chat_prompt.invoke({
        "query": query
    })

    model_with_structure = llm.with_structured_output(KeywordsListOutput)
    response = await model_with_structure.ainvoke(prompt_value)
    keywords = list(set(keywords + response.keywords))

    # 使用扩展后的关键词召回指标信息
    retrieved_metrics_map: dict[str, MetricInfoMySQL] = {}

    logger.info(f"召回指标信息扩展关键词：{keywords}")
    for keyword in keywords:
        embedding = await embedding_client.aembed_query(keyword)
        payloads: list[MetricInfoMySQL] = await metric_qdrant_repository.search(embedding)
        for payload in payloads:
            metric_id = payload.id
            if metric_id not in retrieved_metrics_map:
                retrieved_metrics_map[metric_id] = payload

    retrieved_metrics = list(retrieved_metrics_map.values())

    writer({"type": "progress", "step": "召回指标", "status": "success"})
    logger.info(f"召回指标信息：{list(retrieved_metrics_map.keys())}")
    return {"retrieved_metrics": retrieved_metrics}
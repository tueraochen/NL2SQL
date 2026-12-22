from langchain_core.prompts import ChatPromptTemplate
from langgraph.runtime import Runtime

from app.agent.context import DataAgentContext
from app.agent.keywords_list_output import KeywordsListOutput
from app.agent.llm import llm
from app.agent.state import DataAgentState
from app.core.log import logger
from app.entities.ValueInfo import ValueInfo
from app.prompt.prompt_loader import load_prompt


async def recall_value(state: DataAgentState, runtime: Runtime[DataAgentContext]):
    writer = runtime.stream_writer
    writer({"type": "progress", "step": "召回字段取值", "status": "running"})

    query = state["query"]
    keywords = state["keywords"]

    value_es_repository = runtime.context["value_es_repository"]

    # 使用LLM扩展关键词
    # 获取提示词模板
    chat_prompt = ChatPromptTemplate.from_messages([
        ("human", load_prompt("extend_keywords_for_value_recall")),
    ])
    # 替换占位符
    prompt_value = chat_prompt.invoke({
        "query": query
    })

    model_with_structure = llm.with_structured_output(KeywordsListOutput)
    response = await model_with_structure.ainvoke(prompt_value)
    keywords = list(set(keywords + response.keywords))
    # 使用扩展后的关键词召回字段取值
    values_map: dict[str, ValueInfo] = {}
    logger.info(f"召回字段取值扩展关键词：{keywords}")
    for keyword in keywords:
        values: list[ValueInfo] = await value_es_repository.search(keyword)
        for value in values:
            value_id = value.id
            if value_id not in values_map:
                values_map[value_id] = value

    retrieved_values = list(values_map.values())

    writer({"type": "progress", "step": "召回字段取值", "status": "success"})
    logger.info(f"召回字段取值：{list(values_map.keys())}")

    return {'retrieved_values': retrieved_values}

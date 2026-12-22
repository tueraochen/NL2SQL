import jieba.analyse
from langgraph.runtime import Runtime

from app.agent.state import DataAgentState
from app.core.log import logger


async def extract_keywords(state: DataAgentState,runtime: Runtime):
    # 这个stream_writer就是一个自定义输出数据的工具。
    writer = runtime.stream_writer
    writer({"type":"progress","step":"抽取关键字","status":"running"})
    logger.info(f"用户的问题：{state['query']}")
    # 获取用户的问题
    query = state["query"]
    # 从用户问题里面抽取什么类型的关键词
    allow_pos = (
        "n",  # 名词: 数据、服务器、表格
        "nr",  # 人名: 张三、李四
        "ns",  # 地名: 北京、上海
        "nt",  # 机构团体名: 政府、学校、某公司
        "nz",  # 其他专有名词: Unicode、哈希算法、诺贝尔奖
        "v",  # 动词: 运行、开发
        "vn",  # 名动词: 工作、研究
        "a",  # 形容词: 美丽、快速
        "an",  # 名形词: 难度、合法性、复杂度
        "eng",  # 英文
        "i",  # 成语
        "l",  # 常用固定短语
    )

    # 抽取关键词
    keywords = jieba.analyse.extract_tags(query,allowPOS=allow_pos)
    keywords.append(query)
    # 去除重复的关键词
    keywords = list(set(keywords))
    logger.info(keywords)
    writer({"type": "progress", "step": "抽取关键字", "status": "success"})
    return {"keywords":keywords}

from pydantic import BaseModel, Field


class KeywordsListOutput(BaseModel):
    """输出一组字符串"""
    keywords: list[str] = Field(description="结果列表，每一个元素是关键词")
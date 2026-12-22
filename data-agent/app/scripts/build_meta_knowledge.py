"""
脚本的入口负责从hive库和配置文件中读取数据放入元数据库和向量库以及es库
"""
import argparse
import asyncio
from pathlib import Path

from app.services.meta_knowledge_service import MetaKnowledgeService


async def build(config_path:Path):
    # 调用业务类，存储数据。
    await MetaKnowledgeService(config_path).build()


if __name__ == '__main__':
    # 获取配置信息的路径 调用build方法
    parser = argparse.ArgumentParser("自动化脚本将原始数据存储知识库")
    parser.add_argument("-c","--conf",default="conf/meta_config.yaml")
    args = parser.parse_args()
    config_path = Path(args.conf)
    asyncio.run(build(config_path))
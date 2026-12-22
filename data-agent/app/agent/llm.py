from langchain.chat_models import init_chat_model

from app.conf.app_config import app_config

llm = init_chat_model(model=app_config.llm.model_name,
                      model_provider="deepseek",
                      api_key=app_config.llm.api_key,
                      base_url=app_config.llm.base_url,
                      extra_body={"thinking": {"type": "disabled"}},
                      temperature=0)

if __name__ == '__main__':
    for chunk in llm.stream("1+1=?"):
        print(chunk.text,end="")

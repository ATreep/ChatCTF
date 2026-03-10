import os
from langchain_openai import ChatOpenAI
from langchain_openai import OpenAIEmbeddings

# API Key 
os.environ["VOLCENGINE_API_KEY"] = ""  # TODO: Provide your API Key of volcengine.com

volcengine_base_url = "https://ark.cn-beijing.volces.com/api/v3"

doubao_code_model_name = "doubao-seed-2-0-code-preview-260215"
doubao_flash_model_name = "doubao-seed-1-6-flash-250828"
embedding_model_name = "doubao-embedding-vision-251215"  # embedding model used by RAG

base_url = volcengine_base_url
model_name = doubao_code_model_name
mini_model_name = doubao_flash_model_name
api_key = lambda: os.getenv("VOLCENGINE_API_KEY", "")

def get_model(thinking: bool = True):
    return ChatOpenAI(base_url=base_url, 
                    model=model_name, 
                    api_key=api_key,
                    extra_body={
                            "thinking": {
                                "type": "enabled" if thinking else "disabled", 
                            }
                        })

def get_mini_model():
    return ChatOpenAI(base_url=base_url, 
                    model=mini_model_name, 
                    api_key=api_key,
                    extra_body={
                            "thinking": {
                                "type": "disabled", 
                            }
                        })

def get_embedding_model():
    return OpenAIEmbeddings(base_url=base_url, 
                              model=embedding_model_name, chunk_size=32, 
                              api_key=api_key)


from langchain_core.language_models import BaseChatModel
from langchain.agents import create_agent
from langchain.tools import tool
from langchain.messages import HumanMessage

class LLMExtractor:
    def __init__(self, model: BaseChatModel):
        self.model = model
    
    def extract(self, text: str, extraction_prompt: str) -> str:
        @tool(return_direct=True)
        def result(extracted: str) -> str:
            """
            Give your extract result.
            """
            return extracted
        
        return str(create_agent(self.model, [result], system_prompt="You are an extractor. Extract from the user input according to a required format, give your extract result by `result` tool.\nExtraction requirement: " + extraction_prompt).invoke({
            "messages": [
                HumanMessage(text)
            ]
        }, stream_mode="values")["messages"][-1].content)
from langchain_core.language_models import BaseChatModel
from langchain.agents import create_agent
import textwrap
from langchain.messages import HumanMessage
from langchain.tools import tool

class LLMClassifier:
    def __init__(self, model: BaseChatModel, branches: dict[str, str]):
        self.model = model
        self.branches = branches

    def get_classifier_agent(self):
        @tool(return_direct=True, description=f"Give your finial choice between: {", ".join(self.branches.keys())}")
        def result(choose: str) -> str:
            return choose

        return create_agent(self.model, [result], system_prompt=textwrap.dedent(
                            f"""You are a classifier. 
                            Given the following choices with their description, 
                            classify the purpose of user's input and give your choice by `result` tool.
                            
                            Choices:
                            {"\n".join([f"`{key}`: {value}" for key, value in self.branches.items()])}"""))

    def classify(self, prompt: str) -> str:
        agent = self.get_classifier_agent()
        response = agent.invoke({
            "messages": [
                HumanMessage(prompt)
            ]
        }, stream_mode="values")["messages"][-1]
        
        return str(response.content)
        

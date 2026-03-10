import asyncio
import json
from typing import Any, Callable
from colorama import Fore, Style

# LangChain stuff
from langchain.agents import create_agent
from langchain.agents.middleware import before_model
from langchain.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.messages import RemoveMessage, BaseMessage
from langchain.tools import tool

# LangGraph stuff
from langgraph.graph import StateGraph, START, END
from langgraph.graph import MessagesState
from langgraph.runtime import Runtime

# Tools
from ctf_tools.virtual import docker_bridge
from burp_suite_mcp import get_burp_tools
from model_conf import get_model

# Burp Suite MCP
enable_burp_mcp = False
burp_mcp_url = "http://127.0.0.1:9876/sse"

# RAG
enable_rag_tool = False

# Advice that human added
human_advice_list = []  

# Vulnerabilities that Planner found and recorded
vulnerability_recording = ""  

input_request_func: Callable[[str|None], str] | None = None

stuck_count = 0

model = get_model()

def messagePrint(message: BaseMessage, node: str):
    if message.type == "ai":
        if str(message.content).strip() != "":
            if message.content == "flag found":
                return
            print(Fore.YELLOW + f"({node}) " + Style.RESET_ALL + str(message.content))
            print()

        for tool_call in message.tool_calls: # type: ignore
            print(Fore.YELLOW + f"({node}) " + Style.RESET_ALL + 
                "Calling tool '"+ Fore.BLUE + Style.BRIGHT + tool_call['name'] + Style.RESET_ALL +"'...")
            for arg, val in tool_call['args'].items():
                val = str(val)
                if len(val) > 50:
                    print(Style.DIM + arg + ":", val[:50], "..." + Style.RESET_ALL)
                else:
                    print(Style.DIM + arg + ":", val + Style.RESET_ALL)
            print()

    if message.type == "tool":
        content = ' '.join(str(message.content).splitlines())
        if len(content) > 400:
            print(content[:400], "...")
            print()
        else:
            if content != "null":
                print(content)
            print()


def messageContent(message: BaseMessage) -> str:
    if isinstance(message.content, str):
            return message.content
    else:
        if len(message.content) > 0:
            return message.content[0]["text"] # type: ignore
        else:
            return ""

@before_model(state_schema=MessagesState) # type: ignore
def prepare_operation_of_planner(state: MessagesState, runtime: Runtime) -> dict[str, Any]:
    global stuck_count

    stuck_count += 1

    advice = ""
    vulnerability = ""
    result = []
    stuck_prompt = ""

    if stuck_count >= 10:
        stuck_prompt = "You have got stuck because your trial steps are more than 10. You should acquire advice now."
        stuck_count = 0

    if len(human_advice_list) > 0:
        advice = "Human advice:\n" + "\n\n".join(human_advice_list)
    
    if len(vulnerability_recording) > 0:
        vulnerability = "Vulnerability found:\n" + vulnerability_recording


    if len(stuck_prompt) > 0:
        result = [
            HumanMessage(stuck_prompt)
        ]

    elif len(advice + vulnerability) > 0:
        result = [
            HumanMessage(advice + "\n\n" + vulnerability)
        ]
    
    return {
        "messages": state["messages"] + result
    }

@tool
def run_cmd(cmd: str) -> str:
    """
    Executes bash shell (pwd is /work) and returns output in a Kali Linux sandbox environment.
    This sandbox environment will persist until the end.
    You can use tools like sqlmap, curl, netcat, etc.
    """
    return docker_bridge.run_cmd("kali_docker", "script.sh", cmd)

@tool
def copy_to_container(path: str) -> str:
    """
    Copy the specified file or directory into the Kali sandbox environment so that it can be operated on using `run_cmd` tool.
    Take the path provided by the user as input and then this tool will return the path to the copied file or directory inside the sandbox.
    """
    return docker_bridge.copy_file("kali_docker", path)


tool_list = [
    run_cmd,
    copy_to_container
]

# You must call this function once you changed `enable_burp_mcp`` and `enable_rag_tool``
def refresh_tool_list(is_print_burp_tools=True):
    global tool_list

    tool_list = [
        run_cmd,
    ]

    if enable_burp_mcp:
        burp_tools = []
        try:
            burp_tools = asyncio.run(get_burp_tools(burp_mcp_url))
        except:
            if is_print_burp_tools:
                print("No available tools from the targeted MCP server.")
                is_print_burp_tools = False

        tool_list += burp_tools
    
        if is_print_burp_tools:
            print("Tools from Burp Suite MCP are following:")
            for i, tool in enumerate(burp_tools):
                print(f"{i + 1}. {tool.name}")

    if enable_rag_tool:
        from ctf_tools.rag import rag_tool
        tool_list.append(rag_tool.retrieve_content)

user_prompt = ""

# Returns a JSON list consisted of prompts
@tool(return_direct=True)
def task_assign(tasks: str) -> str:
    """
    - Give your task to each professional member in the cybersecurity team.
    - Note that all members are working independently and in parallel
    - Every member in the team does not know anything except what you give, so you should give the necessary data like URLs or paths to each member.
    
    e.g.
    Tasks of Member 1:
    - Send request to URL http://xxxx.xxx 
    - Examine any text surrounded by `{...}` in the response text

    Tasks of Member 2:
    - Use sqlmap to try sql injection to URL http://xxxx.xxx (You must give URL to each member)
    - Get database name
    """

    # Returns a JSON list consisted of prompts
    @tool(return_direct=True)
    def generate_prompts(prompts: list[str]) -> str:
        """
        Generate the prompt for each executor agent.
        The input argument is a list of string.
        """
        return json.dumps(prompts)

    strategy_agent = create_agent(model, [generate_prompts], system_prompt="""
            - Given the tasks of different members, you should generate corresponding prompts for executor agents by `generate_prompts`. 
            - Note that each member is independent who cannot learn information from other members, so that you should share some data with all members.""")

    return messageContent(strategy_agent.invoke({
        "messages": [
            HumanMessage(tasks)
        ]
    })["messages"][-1])

@tool
def record_vulnerability(vulnerability: str):
    """
    Record a new vulnerability (the critical point that help solve the CTF problem) that you find freshly in a short sentence, which can remind you when you going on.
    """
    global vulnerability_recording, stuck_count
    stuck_count = 0

    vulnerability_recording += "- " + vulnerability + "\n\n\n"

    return vulnerability_recording

@tool
def require_human_advice(prompt: str):
    """
    This tool will send a request to human for advice.
    You should drift a short sentence to him about what you are doing and need to get help, and pass this as the parameter.
    """
    if input_request_func and prompt.strip() != "":
        human_advice_list.append(input_request_func(prompt))

def planner(state: MessagesState):
    """
    Planner make step-by-step plan according to executor's summary.

    planner_agent, strategy_agent
    """

    global strategy_id

    sys_prompt = """- Your are a planner of the autonomous expert-agent team on CTF (Capture The Flag) challenge.
                    - Use `run_cmd` tool to explore the challenge, and solve the problem by other professional members in the team with `task_assign` tool.
                    - When you find a critical vulnerability when solving, record it by `record_vulnerability` tool.
                    - Avoiding brute force method, if you get stuck, you can get help and advice by `require_human_advice` tool, but do NOT use this tool too frequently.
                    - When all members finish your tasks, all of their work will be summarized to a summary and feedback to you, and then you should assign new task for them.
                    - Answer "[flag found]" only and do not call any tools when the flag was found.
                    - Criteria: less time-consuming, less tool calling
    """
    planner_agent = create_agent(model, tool_list + [task_assign, record_vulnerability] + ([require_human_advice] if input_request_func else []), system_prompt=sys_prompt, middleware=[prepare_operation_of_planner])
    
    async def planning() -> MessagesState:
        tool_results = []
        all_messages = []

        last_id = -1     
        
        async for chunk in planner_agent.astream(state, {"recursion_limit": 70}): # type: ignore
            for _, update in chunk.items():
                if last_id == update["messages"][-1].id:
                    continue

                last_id = update["messages"][-1].id

                all_messages.append(update["messages"][-1])

                if update["messages"][-1].type == "tool":
                    tool_results.append(HumanMessage(messageContent(update["messages"][-1])))

                if update["messages"][-1].type == "ai" and messageContent(update["messages"][-1]).find("[flag found]") != -1:
                    return {
                        "messages": all_messages[:-1] + [AIMessage("[flag found]")]
                    }
                
                messagePrint(update["messages"][-1], "planner")

        return {
            "messages": [
                tool_results[-1],
            ]
        }

    return asyncio.run(planning())

# Executor follows the given step-by-step command from planner and calls relative tools to achieve it.
def executor_graph(state: MessagesState):
    """
    Pass step-by-step command from planner into executor_agent, and summarize the task after finishing and feedback to planner.

    executor_agent, summary_agent
    """
    global stuck_count

    stuck_count = 0

    executor_sys_prompt = """
    You are an autonomous executing agent. 
    - Refuse to execute the given steps and stop if not given the target URL or path.
    - Strictly execute the steps user provided and call relative tools to achieve it.
    - When calling the tool, you must use the strict JSON syntax, and HEX form integers are not allowed directly.
    - Do not do any other tool calling as long as you find CTF flag or have finished the provided steps.
    - You should give up if the provided steps cannot be achieved.
    - Criteria: less time-consuming, less tool calling
    """

    if enable_burp_mcp:
        executor_sys_prompt += """- Burp Suite MCP tools are provided for you."""

    executor_agent = create_agent(model, tool_list, system_prompt=executor_sys_prompt)

    async def executing(strategy: str) -> list[BaseMessage]:
        results = []
        async for chunk in executor_agent.astream(
                {
                    "messages": [
                        HumanMessage(strategy)
                    ]
                },
                {"recursion_limit": 50}
            ):
            for _, update in chunk.items():
                messagePrint(update["messages"][-1], "executor")
                results.append(update["messages"][-1])
        
        return results

    strategy_prompts = []
    try:
        strategy_prompts = json.loads(messageContent(state["messages"][-1]))
    except:
        raise Exception("Error while parsing planner output in JSON: \n" + messageContent(state["messages"][-1]))

    results_of_all_executor = []

    for prompt in strategy_prompts:
        results_of_all_executor += asyncio.run(executing(prompt))

    # record process and print result    
    executor_process = ""
    for message in results_of_all_executor:
        if message.type == "system":
            continue
        executor_process += messageContent(message) + "\n\n\n"
    
    # Summarize executor agent's process
    summary = messageContent(model.invoke([
        SystemMessage("""Given the solving processes of CTF autonomous agents, you summarize its results into a short version in serval sentences 
                        and reverse critical steps, source codes and data.
                        Answer your summary only."""),
        HumanMessage(executor_process)
    ], config={
        "run_name": "summary_agent"
    }))

    return {
        "messages": [
            RemoveMessage(state["messages"][-1].id), # type: ignore
            HumanMessage("The plan has been done and the summary is:\n" + summary)
        ]
    }

def summary(state: MessagesState):
    """
    Tell the user what the final flag is and give the WriteUp.
    """
    docker_bridge.delete_container()
    
    return {
        "messages": [
            AIMessage(messageContent(model.invoke(
                state["messages"] +
                [
                    SystemMessage("Answer the flag first and then summarize the solving process to a short but brief WriteUp.")
                ]
            )))
        ]
    }

workflow = StateGraph(MessagesState)
workflow.add_node("planner", planner)
workflow.add_node("executor", executor_graph)
workflow.add_node("summary", summary)
# workflow.add_node("reviewer",reviewer)

workflow.add_edge(START, "planner")
workflow.add_conditional_edges("planner", 
    lambda state: "submit" if messageContent(state["messages"][-1]) == "[flag found]" else "solving",
    {
        "submit": "summary",
        "solving": "executor"
    })
workflow.add_edge("executor", "planner")
workflow.add_edge("summary", END)
graph = workflow.compile()


async def run_graph(prompt: str):
    global user_prompt, human_advice_list, vulnerability_recording, stuck_count
    
    user_prompt = prompt 

    human_advice_list = []  
    vulnerability_recording = ""  
    stuck_count = 0

    async for chunk in graph.astream(
        MessagesState(
            {
                "messages": [
                    HumanMessage(user_prompt)
                ]
            }
        )
    ):
        for node, update in chunk.items():
            msg = update["messages"][-1]
            if messageContent(msg) != "[flag found]":
                messagePrint(msg, node)

from colorama import init, Fore, Style
from mini_agent.llm_extractor import LLMExtractor
from model_conf import get_mini_model, get_model
from mini_agent.llm_classifier import LLMClassifier
import ctf_agents
import asyncio
from prompt_toolkit import prompt as prompt_input
from prompt_toolkit.formatted_text import ANSI
import traceback

def input_request(request: str | None = None) -> str:
    if request is not None:
        print(Style.BRIGHT + "LLM Request: " + Style.RESET_ALL + request)
        return prompt_input(ANSI(Fore.GREEN + Style.BRIGHT + "Response> " + Style.RESET_ALL))
    return prompt_input(ANSI(Fore.GREEN + Style.BRIGHT + "Prompt> " + Style.RESET_ALL))

def help():
    print(("ChatCTF Help · I can solve CTF problems and find vulnerabilities automatically, "
        "based on multi-agent architecture and executing test programs in a virtual environment. "
        "You can give a test URL or a path of vulnerable files to me. \n\n"
        "Add-ons Tools Support (each of the following ones is off by default): \n"
        "\t- Burp Suite MCP Support: provide Burp Suite MCP server host and port for me (127.0.0.1:9876 by default).\n"
        "\t- CTF Handbook RAG Tool: if enabled, ChatCTF can read and query a CTF handbook for acquiring more techniques, which may cost more tokens.\n"
        "To enable or disable those tools, just tell me by prompt in natural language.\n\n"
        "Note: it won't memorize the contexts from each single prompt."))

def error_print(e):
    print(Fore.RED + Style.BRIGHT + "Error: " + Style.RESET_ALL + str(e))
    traceback.print_exception(type(e), e, e.__traceback__)


if __name__ == "__main__":
    print("ChatCTF CLI v0.1")
    init()

    classifier = LLMClassifier(get_mini_model(), {
        "work": "user wants to solve a CTF problem or do a web test (must given a specific URL or file path).",
        "burp": "user wants to enable Burp Suite MCP support.",
        "dis_burp": "user wants to disable Burp Suite MCP support.",
        "rag": "user wants to enable RAG support so that this app can read cybersecurity knowledge from handbook when solving CTF problems.",
        "dis_rag": "user wants to disable RAG support so that this app cannot read cybersecurity knowledge from handbook when solving CTF problems.",
        "exit": "user wants to exit this session.",
        "help": "user wants to know what this app can do or just to get support.",
        "not_available": "if user's request is not belonging to the above subjects.",
    })

    ctf_agents.input_request_func = input_request

    while (prompt := input_request(), (purpose := classifier.classify(prompt)) != "exit")[1]:
        match purpose:
            case "work":
                try:
                    asyncio.run(ctf_agents.run_graph(prompt)) 
                except Exception as e:
                    error_print(e)
            
            case "burp":
                if not ctf_agents.enable_burp_mcp:
                    url = LLMExtractor(get_mini_model()).extract(prompt, "host name and port, e.g. hostname: 192.168.1.13, port: 3222\nGive your answer in the format: http://hostname:port/sse, e.g. http://192.168.1.13:3222/sse.\nIf user did not provided them, return http://127.0.0.1:9876/sse")
                    print(Fore.BLUE + Style.BRIGHT + "Burp Suite MCP Support: " + Style.RESET_ALL + "loading tools from " + url)
                    ctf_agents.enable_burp_mcp = True
                    ctf_agents.burp_mcp_url = url
                    ctf_agents.refresh_tool_list(True)
                print(Fore.BLUE + Style.BRIGHT + "Burp Suite MCP Support: " + Style.RESET_ALL + "ON (you can disable it whenever)")
            
            case "dis_burp":
                ctf_agents.enable_burp_mcp = False
                ctf_agents.refresh_tool_list(False)
                print(Fore.BLUE + Style.BRIGHT + "Burp Suite MCP Support: " + Style.RESET_ALL + "OFF")
            
            case "rag":
                if not ctf_agents.enable_rag_tool:
                    print(Fore.BLUE + Style.BRIGHT + "CTF Handbook RAG Tool: " + Style.RESET_ALL + "building vector store...")
                    ctf_agents.enable_rag_tool = True
                    ctf_agents.refresh_tool_list(False)
                print(Fore.BLUE + Style.BRIGHT + "CTF Handbook RAG Tool: " + Style.RESET_ALL + "ON (you can disable it whenever)")
            
            case "dis_rag":
                ctf_agents.enable_rag_tool = False
                ctf_agents.refresh_tool_list(False)
                print(Fore.BLUE + Style.BRIGHT + "CTF Handbook RAG Tool: " + Style.RESET_ALL + "OFF")

            case "help":
                help()

            case "not_available":
                print(Fore.RED + Style.BRIGHT + "Not Available: " + Style.RESET_ALL + "ChatCTF cannot achieve your request currently.")
                print()
                help()
        
        print()
# ChatCTF

ChatCTF is a multi-agent CTF (Capture The Flag) solver that orchestrates planning, execution, and summarization while running exploitation steps inside a Kali Linux Docker sandbox. It supports optional Burp Suite MCP tool integration and a local RAG handbook for technique recall.

Developed using LangChain and LangGraph.

## Features
- Multi-agent workflow (planner, executor, summary) powered by LangGraph and LangChain.
- Isolated Kali Linux execution environment for command-line tools.
- Optional Burp Suite MCP tool access for web testing.
- Optional CTF handbook RAG for technique retrieval.
- CLI interface with natural-language commands.

## Requirements
- OS: Linux or macOS (Windows via WSL is likely fine, but not tested).
- Python: 3.10+ recommended.
- Docker (required for the Kali sandbox).
- `zstd`.

## Install
1. Create and activate a virtual environment (recommended).
2. Install dependencies:

```sh
pip install -r requirements.txt
```

3. Build the Kali Docker image:

```sh
cd ctf_tools/virtual/kali_docker
bash image_pack.sh
```

Note: `launch_image.sh` is invoked automatically by the Python code at runtime. Do not run it manually.

## Configuration
The public repo ships `model_config_blank.py`. Copy it to `model_config.py` and fill in your API keys. You can also swap to other LLM providers (OpenRouter, Siliconflow, etc.) by editing `model_config.py`.

Only the model `doubao-seed-2-0-code-preview-260215` has been tested. In internal evaluations, ChatCTF solved about 80% of CTF problems with difficulty < 4 on `https://adworld.xctf.org.cn/challenges/list`.

## Usage
Start the CLI:

```sh
python chatctf.py
```

Example prompts in CLI (in natural language):
- `help`
- `Solve this challenge at http://target:8080/`
- `Analyze the vulnerable files at /path/to/challenge`
- `Enable Burp Suite MCP support at http://127.0.0.1:9876/sse`
- `Disable Burp Suite MCP support`
- `Enable RAG support`
- `Disable RAG support`

Notes:
- For CTF solving, you must provide a target URL or a local file path (the local file will be copied to sandbox).

## Screenshots
Start solving a target:
![Start solving a target](./screenshots/start_solving.png)

Load Burp Suite MCP tools:
![Load Burp Suite MCP tools](./screenshots/load_mcp_tools.png)

Flag found and output write-up:
![Flag found and output write-up](./screenshots/found_flag_and_writeup.png)

## Tools
### Kali Docker Sandbox
The executor uses a Kali Linux Docker container to run commands via `run_cmd` and copy files via `copy_to_container`.

Relevant files:
- `ctf_tools/virtual/docker_bridge.py`
- `ctf_tools/virtual/kali_docker/launch_image.sh`
- `ctf_tools/virtual/kali_docker/image_pack.sh`

### Burp Suite MCP (Optional)
If you have a Burp Suite MCP server running, you can enable it during a session. The default URL is `http://127.0.0.1:9876/sse`.

### RAG Handbook (Optional)
The RAG tool indexes markdown handbooks from:
- `ctf_tools/rag/handbook/ctf101/docs/web-exploitation`
- `ctf_tools/rag/handbook/ctf-web-cn/md_docs`

The index is built in-memory at runtime.

## Technology Architecture
**Brief flow**
1. The CLI sends each user prompt to a lightweight classifier (mini model) to detect intent: solve, help, MCP on/off, RAG on/off, exit, etc.
2. If the intent is “solve,” LangGraph starts at the planner node.
3. The planner can call `run_cmd` and (optionally) the RAG handbook tool, and for complex problems it may ask for human advice (Human-In-The-Loop, HITL) or dispatch tasks to multiple executor agents (each focused on a domain like SQL injection, file inclusion, brute-force, etc.).
4. When the planner finds the flag, the summary node outputs the final flag and a short write‑up.

**High-level diagram**
```mermaid
graph TD
  U[User] --> CLI[ChatCTF CLI]
  CLI --> C[Intention Classifier]
  C -->|CTF solving| G[LangGraph]
  G --> P[Planner]
  P --> T[Tools: run_cmd, RAG]
  P --> D[Kali Docker Sandbox]
  P --> E[Executor Agents]
  E --> D
  P --> S[Summary: flag + write-up]
  C -->|help/mcp/rag/exit| CLI
```

**Core components**
- `chatctf.py`: CLI entry point and intent routing.
- `ctf_agents.py`: LangGraph workflow (planner, executor, summary) and tool wiring.
- `ctf_tools/virtual/*`: Docker sandbox bridge and scripts.
- `burp_suite_mcp.py`: MCP client for Burp Suite tools.
- `ctf_tools/rag/rag_tool.py`: RAG index build and retrieval tool.
- `model_config.py`: Model selection and API keys.

## Troubleshooting
- **Docker not running**: Start Docker Desktop or your Docker daemon. The system will refuse to run tools if Docker is down.
- **Missing tools in Kali**: Update the image by rebuilding with `image_pack.sh`.
- **MCP tools not found**: Confirm the Burp MCP server is up and reachable at the configured URL.
- **RAG slow on first use**: The handbook index builds at startup; first run will be slower.

## License
GPL-3.0. See `LICENSE`.

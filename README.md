[English README](README.en.md)

# ChatCTF

ChatCTF 是一个多智能体 CTF（Capture The Flag）求解器，基于 Kali Linux Docker 沙箱执行利用步骤，并由规划、执行、总结三个阶段协作完成解题流程。它支持可选的 Burp Suite MCP 工具集成与本地 RAG 手册检索。

使用 LangChain 与 LangGraph 开发。

## 特性
- 基于 LangGraph 与 LangChain 的多智能体流程（planner / executor / summary）。
- 使用 Kali Linux Docker 沙箱隔离执行命令行工具。
- 可选 Burp Suite MCP 工具接入。
- 可选 CTF 手册 RAG 检索。
- CLI 交互，支持自然语言指令。

## 运行要求
- OS：Linux 或 macOS（Windows 建议使用 WSL，未严格测试）。
- Python：建议 3.10+。
- Docker（Kali 沙箱必需）。
- `zstd`。

## 安装
1. 创建并激活虚拟环境（推荐）。
2. 安装依赖：

```sh
pip install -r requirements.txt
```

3. 构建 Kali Docker 镜像：

```sh
cd ctf_tools/virtual/kali_docker
bash image_pack.sh
```

注意：`launch_image.sh` 会在运行时由 Python 自动调用，请勿手动执行。

## 配置
公开仓库会提供 `model_config_blank.py`。请将其复制为 `model_config.py` 并填入你的 API Key。你也可以通过修改 `model_config.py` 切换到其他 LLM 提供方（如 OpenRouter、Siliconflow 等）。

目前仅测试过模型 `doubao-seed-2-0-code-preview-260215`。内部评估中，ChatCTF 在 `https://adworld.xctf.org.cn/challenges/list` 的难度 < 4 题目上可解决约 80%。

## 使用方法
启动 CLI：

```sh
python chatctf.py
```

CLI 示例指令（自然语言）：
- `help`
- `Solve this challenge at http://target:8080/`
- `Analyze the vulnerable files at /path/to/challenge`
- `Enable Burp Suite MCP support at http://127.0.0.1:9876/sse`
- `Disable Burp Suite MCP support`
- `Enable RAG support`
- `Disable RAG support`

说明：
- 进行 CTF 求解时必须提供目标 URL 或本地文件路径（本地文件会被拷贝进沙箱）。

## 截图
开始求解目标：
![Start solving a target](./screenshots/start_solving.png)

加载 Burp MCP 工具：
![Load Burp Suite MCP tools](./screenshots/load_mcp_tools.png)

找到 flag 并输出 write-up：
![Flag found and output write-up](./screenshots/found_flag_and_writeup.png)

## 工具
### Kali Docker 沙箱
执行器通过 Kali Linux Docker 容器运行命令，支持 `run_cmd` 与 `copy_to_container`。

相关文件：
- `ctf_tools/virtual/docker_bridge.py`
- `ctf_tools/virtual/kali_docker/launch_image.sh`
- `ctf_tools/virtual/kali_docker/image_pack.sh`

### Burp Suite MCP（可选）
如已运行 Burp Suite MCP 服务，可在会话中启用。默认 URL 为 `http://127.0.0.1:9876/sse`。

### RAG 手册（可选）
RAG 工具会索引以下手册：
- `ctf_tools/rag/handbook/ctf101/docs/web-exploitation`
- `ctf_tools/rag/handbook/ctf-web-cn/md_docs`

索引会在运行时构建并保存在内存中。

## 技术架构
**简要流程**
1. CLI 将每条用户指令交给轻量级分类器（mini model）判断意图：求解、帮助、MCP 开关、RAG 开关、退出等。
2. 若意图为“求解”，LangGraph 从 planner 节点启动。
3. planner 可调用 `run_cmd` 与（可选）RAG 手册工具；复杂问题时可请求人工建议（HITL）或分发任务给多个 executor（每个 executor 负责特定方向：SQL 注入、文件包含、暴力破解等）。
4. 当 planner 找到 flag，summary 节点输出最终 flag 与简要 write-up。

**高层示意图**
```mermaid
graph TD
  U[User] --> CLI[ChatCTF CLI]
  CLI --> C[意图分类器]
  C -->|CTF 求解| G[LangGraph]
  G --> P[Planner]
  P --> T[工具: run_cmd, RAG]
  P --> D[Kali Docker 沙箱]
  P --> E[Executor Agents]
  E --> D
  P --> S[Summary: flag + write-up]
  C -->|help/mcp/rag/exit| CLI
```

**核心组件**
- `chatctf.py`：CLI 入口与意图分流。
- `ctf_agents.py`：LangGraph 流程（planner / executor / summary）与工具连接。
- `ctf_tools/virtual/*`：Docker 沙箱桥接与脚本。
- `burp_suite_mcp.py`：Burp Suite MCP 客户端。
- `ctf_tools/rag/rag_tool.py`：RAG 索引与检索工具。
- `model_config.py`：模型选择与 API Key。

## 常见问题
- **Docker 未运行**：启动 Docker Desktop 或 Docker daemon。未启动会导致工具无法执行。
- **Kali 工具缺失**：重新执行 `image_pack.sh` 构建镜像。
- **MCP 工具不可用**：确认 Burp MCP 服务已启动且 URL 可访问。
- **RAG 首次较慢**：首次会构建索引，速度较慢属正常。

## 许可证
GPL-3.0，详见 `LICENSE`。

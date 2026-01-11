# S12: Agentic Query Assistant (Antigravity)

Welcome to **S12**, a powerful agentic AI system designed for complex web navigation, form automation, and multi-source information retrieval.

##  Identity: Antigravity
This agent operates under the identity of **Antigravity** (often referred to as the **Master** in test scenarios). It is an autonomous agentic system built to solve multi-step reasoning tasks and interact with the web just like a human.

## [Start] Getting Started

### Installation
1. Ensure you have Python 3.11+ installed.
2. Install the required dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Install Playwright browsers:
   ```bash
   playwright install chromium
   ```

### Configuration
1. Create a `.env` file in the root directory and add your Gemini API key:
   ```env
   GEMINI_API_KEY=your_api_key_here
   ```
2. Verify MCP server configurations in `config/mcp_server_config.yaml`.

##  Main Entry Points

### 1. Interactive Assistant (`main.py`)
This is the primary way to interact with the system. It runs a persistent session loop where you can ask complex questions, and the agent will use its tools (including the browser) to find answers.
```bash
python main.py
```

### 2. Browser Agent Test (`test_browser_agent.py`)
A specialized script for testing the browser automation capabilities, such as filling out Google Forms and handling randomized field orders.
```bash
python test_browser_agent.py
```

##  Core Features
- **Autonomous Web Navigation**: Powered by Playwright and a specialized Browser Agent.
- **MCP Integration**: Multi-Agent Control Plane (MCP) for extensible tool usage.
- **Semantic Form Filling**: Advanced label-to-input mapping for handling complex and randomized web forms.
- **Persistent Memory**: Uses `MemorySearch` to retrieve relevant context from previous interactions and local documents.
- **Robust Error Handling**: Built-in reflection and retry logic for recovering from navigation or process errors.

##  Example Queries
- "Go to https://forms.gle/6Nc6QaaJyDvePxLv7 and fill out the form."

- "Summarize this page: https://theschoolof.ai/"


---
*Created by the Antigravity Team.*

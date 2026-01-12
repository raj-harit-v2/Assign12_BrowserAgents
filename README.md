# S12: Agentic Query Assistant

Welcome to **S12**, a powerful agentic AI system designed for complex web navigation, form automation, and multi-source information retrieval.

## 🤖 Identity: Autonomous Browser Agent
This agent is an autonomous reasoning system built to solve multi-step tasks and interact with the web dynamically. It is designed to be **data-agnostic**, discovering clues and pre-filled information directly from the web page structure.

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

## 🚀 Main Entry Points

### 1. Interactive Assistant (`main.py`)
The primary interactive session loop for complex queries.
```bash
python main.py
```

### 2. Browser Agent Test (`test_browser_agent.py`)
A specialized script for testing form automation, dynamic discovery, and post-submission verification.
```bash
python test_browser_agent.py
```

## ✨ Core Features
- **Dynamic Discovery Phase**: Scans internal form metadata (`FB_PUBLIC_LOAD_DATA_`) and HTML structures to find hidden clues and pre-filled values.
- **Semantic Form Filling**: Advanced mapping of intent/clues to form labels, handling randomized field orders effortlessly.
- **Login Status Awareness**: Detects and reports optional sign-in prompts without interrupting the workflow.
- **Post-Submission Analysis**: Automatically clicks "View score", switches tabs if necessary, and summarizes the final results (Score, Correct/Incorrect fields).
- **Security-First Design**: Explicitly rejects interactions with report/abuse links and avoids hardcoded test strings.
- **Persistent Memory**: Retrieves context from previous sessions and local documents via `MemorySearch`.

## 📝 Example Queries
- "Go to https://forms.gle/6Nc6QaaJyDvePxLv7 and fill out the form using dynamic discovery."
- "Summarize this page and check for any interactive elements: https://theschoolof.ai/"

---
*Developed for advanced agentic coding scenarios.*

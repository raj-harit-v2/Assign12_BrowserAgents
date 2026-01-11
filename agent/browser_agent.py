import json
import asyncio
from pathlib import Path
from agent.model_manager import ModelManager
from browserMCP.mcp_tools import handle_tool_call
from browserMCP.mcp_utils.utils import get_browser_session
from browserMCP.mcp_utils.page_to_enhanced_json import get_enhanced_page_json
from utils.utils import log_step, log_error, log_json_block
from utils.json_parser import parse_llm_json

class BrowserAgent:
    def __init__(self, prompt_path: str, multi_mcp=None):
        self.prompt_path = prompt_path
        self.model = ModelManager()
        self.multi_mcp = multi_mcp
        self.history = []

    async def run(self, instruction: str) -> str:
        log_step(f"[Start] Browser Agent started: {instruction}", symbol="")
        
        max_steps = 20
        last_error = None
        
        for step in range(max_steps):
            log_step(f"Step {step+1}/{max_steps}", symbol="")
            
            # 1. Get current page state
            try:
                browser_session = await get_browser_session()
                if browser_session is None:
                    return "Browser Agent failed: No active browser session found."
                page = await browser_session.get_current_page()
                
                # Use enhanced JSON for structured page understanding
                page_structure = await get_enhanced_page_json(browser_session)
                
                state = {
                    "instruction": instruction,
                    "current_tab": f"URL: {page.url}",
                    "history": [f"{h['action']}({h['args']}) -> {h.get('result', 'error')}" for h in self.history[-5:]],
                    "page_structure": page_structure,
                    "last_action_error": last_error
                }
            except Exception as e:
                log_error("Error getting browser state", e)
                return f"Browser Agent failed during state extraction: {str(e)}"

            # 2. Get decision from LLM
            prompt_template = Path(self.prompt_path).read_text(encoding="utf-8")
            full_prompt = f"{prompt_template}\n\n### Current Browser State\n\n```json\n{json.dumps(state, indent=2)}\n```"
            
            try:
                response = await self.model.generate_text(full_prompt)
                decision = parse_llm_json(response, required_keys=["reflection", "actions"])
            except Exception as e:
                log_error("Error parsing Browser Agent decision", e)
                # Retry once if parsing fails
                try:
                    log_step("Retrying decision with clarification...", symbol="[Refreshing]")
                    response = await self.model.generate_text(full_prompt + "\n\nIMPORTANT: Return ONLY valid JSON.")
                    decision = parse_llm_json(response, required_keys=["reflection", "actions"])
                except:
                    return f"Browser Agent failed: Could not get valid JSON decision. {str(e)}"

            log_json_block(f" Browser Reflection (Step {step+1})", decision["reflection"])
            
            # 3. Execute actions
            actions = decision.get("actions", [])
            if not actions:
                log_step("No actions provided by agent. Waiting...", symbol="")
                await asyncio.sleep(2)
                continue

            last_error = None
            for action in actions:
                name = action.get("name")
                args = action.get("arguments", {})
                
                if name == "done":
                    log_step(f"[Ok] Browser Agent task complete: {args.get('message')}", symbol="[Finish]")
                    return args.get("message", "Task completed.")

                log_step(f" Action: {name}", symbol="")
                try:
                    # BLOCK: Report / Meta distrations
                    action_desc = " ".join([str(v) for v in args.values()]).lower()
                    if any(x in action_desc for x in ["report", "abuse", "privacy", "terms"]):
                        log_step(f"[Stopped] REJECTED: Attempted to interact with meta link '{action_desc}'. Skipping.", symbol="")
                        self.history.append({"action": name, "args": args, "result": "Action rejected: Link is meta/legal noise."})
                        continue

                    # PAUSE/CONFIRM: Submit (DO NOT SUBMIT)
                    if any(x in action_desc for x in ["submit", "send"]):
                         log_step("[Stopped] PAUSE: SUBMIT DETECTED. Stopping for user inspection.", symbol="[Warning]")
                         return f"I have filled all the fields and am ready for your inspection. I will NOT submit the form as per your instructions. \n\nHistory Summary:\n{self._get_history_summary()}"

                    # Direct tool call via handle_tool_call (bypass MultiMCP/SSE for standalone reliability)
                    tool_results = await handle_tool_call(name, args)
                    result_text = tool_results[0]["text"] if tool_results else "No output"
                    
                    self.history.append({"action": name, "args": args, "result": result_text})
                    log_step(f" Result: {result_text[:150]}...", symbol="")
                    
                    # If action failed in the tool level (e.g. element not found)
                    if "[Error]" in result_text or "Error" in result_text:
                        last_error = result_text
                except Exception as e:
                    last_error = f"Action {name} crashed: {str(e)}"
                    log_error(last_error)
                    self.history.append({"action": name, "args": args, "error": last_error})
                
                # Small delay between multiple actions in one step
                await asyncio.sleep(0.5)

            # 4. Automatic "Refresh" is inherent in the next loop iteration (gets fresh state)
            # We add a small sleep to let the page settle
            await asyncio.sleep(1)

        return "Browser Agent reached maximum steps (20) without completion."

    def _get_history_summary(self) -> str:
        """Helper to summarize form filling history for verification"""
        summary = []
        for h in self.history:
            action = h.get('action')
            args = h.get('args', {})
            if action in ['input_text', 'semantic_fill']:
                summary.append(f"  - {args.get('text') or args.get('value')} into '{args.get('index') or args.get('label')}'")
            elif action == 'select_dropdown_option':
                summary.append(f"  - Selected '{args.get('text')}' for '{args.get('index')}'")
        return "\n".join(summary) if summary else "No form actions recorded yet."

    async def close(self):
        """Cleanly close the browser session if it exists"""
        try:
            # Commented out to keep browser open for user inspection as requested
            # from browserMCP.mcp_utils.utils import stop_browser_session
            # await stop_browser_session()
            log_step("Browser session kept open for inspection.", symbol="[Info]")
        except Exception as e:
            # Ignore pipe errors on Windows
            if "closed pipe" not in str(e).lower():
                log_error("Uncaught error closing browser", e)

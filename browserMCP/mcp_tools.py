import asyncio
import json
import os
from pathlib import Path
import sys
from mcp.types import Tool

# Add the parent directory to Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Import all the necessary modules
from browserMCP.controller.views import (
    OpenTabAction, ClickElementAction, InputTextAction, GoToUrlAction,
    SearchGoogleAction, DoneAction, SwitchTabAction, CloseTabAction,
    ScrollAction, SendKeysAction, DragDropAction, NoParamsAction,
    WaitAction, ExtractContentAction, GetAxTreeAction, ScrollToTextAction,
    GetDropdownOptionsAction, SelectDropdownOptionAction,
    GoogleSheetsRangeAction, GoogleSheetsTextAction, GoogleSheetsUpdateAction
)
from browserMCP.mcp_utils.mcp_models import (
    SuccessOutput, SnapshotOutput, ScreenshotOutput, ElementsOutput, 
    ActionResultOutput, SnapshotInputAction, ScreenshotInputAction,
    InteractiveElementsInputAction, StructuredElementsOutput
)
from browserMCP.mcp_utils.utils import (
    execute_controller_action, get_browser_session, stop_browser_session,
    ensure_browser_session,
    filter_essential_interactive_elements, format_elements_for_llm,
    create_structured_elements_output, format_structured_output,
    normalize_url, validate_normalized_url, save_base64_as_png, get_image_info,
    take_clean_screenshot
)
from browserMCP.mcp_utils.page_to_markdown import get_comprehensive_page_markdown
from browserMCP.mcp_utils.page_to_enhanced_json import get_enhanced_page_json

def get_tools() -> list[Tool]:
    """Return all available MCP tools"""
    return [
        # Core Browser Actions
        Tool(
            name="open_tab",
            description="Open a new browser tab with the specified URL",
            inputSchema={
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "URL to open"}
                },
                "required": ["url"]
            }
        ),
        Tool(
            name="go_to_url",
            description="Navigate to URL in the current tab",
            inputSchema={
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "URL to navigate to"}
                },
                "required": ["url"]
            }
        ),
        Tool(
            name="go_back",
            description="Go back to the previous page",
            inputSchema={"type": "object", "properties": {}}
        ),
        Tool(
            name="search_google",
            description="Search the query in Google in the current tab",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"}
                },
                "required": ["query"]
            }
        ),
        
        # Element Interaction
        Tool(
            name="click_element_by_index",
            description="Click an element by its index in the current page",
            inputSchema={
                "type": "object",
                "properties": {
                    "index": {"type": "integer", "description": "Element index to click"},
                    "id": {"type": "integer", "description": "Element ID (alternative to index)"}
                },
                "required": []
            }
        ),
        Tool(
            name="input_text",
            description="Input text into an interactive element",
            inputSchema={
                "type": "object",
                "properties": {
                    "index": {"type": "integer", "description": "Element index"},
                    "id": {"type": "integer", "description": "Element ID (alternative to index)"},
                    "text": {"type": "string", "description": "Text to input"}
                },
                "required": ["text"]
            }
        ),
        Tool(
            name="fill_form_field_by_label",
            description="Input text into a form field identifying it by its label or question text (fuzzy match)",
            inputSchema={
                "type": "object",
                "properties": {
                    "label": {"type": "string", "description": "Exact or partial text of the form label/question"},
                    "text": {"type": "string", "description": "Value to input into the field"}
                },
                "required": ["label", "text"]
            }
        ),
        Tool(
            name="click_button_by_text",
            description="Click a button or link by its exact or partial text (fuzzy match)",
            inputSchema={
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "Button/Link text to click"}
                },
                "required": ["text"]
            }
        ),
        Tool(
            name="send_keys",
            description="Send special keys like Escape, Backspace, Enter, or shortcuts like Control+C",
            inputSchema={
                "type": "object",
                "properties": {
                    "keys": {"type": "string", "description": "Keys to send"}
                },
                "required": ["keys"]
            }
        ),
        Tool(
            name="type_at_focus",
            description="Type text into the currently focused element (no index required). Useful after pressing Tab.",
            inputSchema={
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "Text to type"}
                },
                "required": ["text"]
            }
        ),
        
        # Scrolling
        Tool(
            name="scroll_down",
            description="Scroll down the page by pixel amount - if none given, scroll one page",
            inputSchema={
                "type": "object",
                "properties": {
                    "pixels": {"type": "integer", "description": "Pixels to scroll", "default": 500}
                }
            }
        ),
        Tool(
            name="scroll_up",
            description="Scroll up the page by pixel amount - if none given, scroll one page",
            inputSchema={
                "type": "object",
                "properties": {
                    "pixels": {"type": "integer", "description": "Pixels to scroll", "default": 500}
                }
            }
        ),
        Tool(
            name="scroll_to_text",
            description="Scroll to specific text on the page",
            inputSchema={
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "Text to scroll to"}
                },
                "required": ["text"]
            }
        ),
        
        # Tab Management
        Tool(
            name="switch_tab",
            description="Switch to a specific tab",
            inputSchema={
                "type": "object",
                "properties": {
                    "page_id": {"type": "integer", "description": "Tab (Page) ID to switch to"}
                },
                "required": ["page_id"]
            }
        ),
        Tool(
            name="close_tab",
            description="Close a specific tab",
            inputSchema={
                "type": "object",
                "properties": {
                    "page_id": {"type": "integer", "description": "Tab (Page) ID to close"}
                },
                "required": ["page_id"]
            }
        ),
        
        # Dropdown Actions
        Tool(
            name="get_dropdown_options",
            description="Get all options from a native dropdown element",
            inputSchema={
                "type": "object",
                "properties": {
                    "index": {"type": "integer", "description": "Dropdown element index"},
                    "id": {"type": "integer", "description": "Dropdown element ID (alternative to index)"}
                },
                "required": []
            }
        ),
        Tool(
            name="select_dropdown_option",
            description="Select dropdown option by text",
            inputSchema={
                "type": "object",
                "properties": {
                    "index": {"type": "integer", "description": "Dropdown element index"},
                    "id": {"type": "integer", "description": "Dropdown element ID (alternative to index)"},
                    "text": {"type": "string", "description": "Option text to select"}
                },
                "required": ["text"]
            }
        ),
        
        # Drag and Drop
        Tool(
            name="drag_drop",
            description="Drag and drop elements or between coordinates - useful for canvas, sliders, file uploads",
            inputSchema={
                "type": "object",
                "properties": {
                    "from_index": {"type": "integer", "description": "Source element index"},
                    "to_index": {"type": "integer", "description": "Target element index"}
                },
                "required": ["from_index", "to_index"]
            }
        ),
        
        # Content Extraction
        Tool(
            name="get_enhanced_page_structure",
            description="Get comprehensive page structure as JSON with all content AND interactive element IDs",
            inputSchema={"type": "object", "properties": {}}
        ),
        Tool(
            name="get_comprehensive_markdown",
            description="Get comprehensive page markdown with all content AND interactive element IDs",
            inputSchema={"type": "object", "properties": {}}
        ),
        Tool(
            name="save_pdf",
            description="Save PDF from current page by temporarily removing overlays",
            inputSchema={"type": "object", "properties": {}}
        ),
        
        # Utility Actions
        Tool(
            name="wait",
            description="Wait for specified number of seconds (default 3)",
            inputSchema={
                "type": "object",
                "properties": {
                    "seconds": {"type": "integer", "description": "Seconds to wait", "default": 3}
                }
            }
        ),
        Tool(
            name="done",
            description="Complete task - indicates if task is finished successfully or not",
            inputSchema={
                "type": "object",
                "properties": {
                    "success": {"type": "boolean", "description": "Whether task completed successfully"},
                    "message": {"type": "string", "description": "Completion message"}
                },
                "required": ["success"]
            }
        ),
        
        # Browser State Inspection
        Tool(
            name="get_session_snapshot",
            description="Get current browser session snapshot with elements and optional screenshot saved as PNG file",
            inputSchema={
                "type": "object",
                "properties": {
                    "include_screenshot": {"type": "boolean", "description": "Include screenshot saved as PNG file", "default": False},
                    "include_overlays": {"type": "boolean", "description": "Include browser automation overlays in screenshot", "default": False}
                }
            }
        ),
        Tool(
            name="take_screenshot",
            description="Take a screenshot of the current page and save as PNG file (returns file path, not base64)",
            inputSchema={
                "type": "object",
                "properties": {
                    "full_page": {"type": "boolean", "description": "Take full page screenshot", "default": False},
                    "include_overlays": {"type": "boolean", "description": "Include browser automation overlays", "default": False}
                }
            }
        ),
        Tool(
            name="get_interactive_elements",
            description="Get interactive elements with smart viewport and strict filtering",
            inputSchema={
                "type": "object",
                "properties": {
                    "viewport_mode": {"type": "string", "description": "visible or all", "default": "visible"},
                    "strict_mode": {"type": "boolean", "description": "Use strict filtering", "default": True},
                    "structured_output": {"type": "boolean", "description": "Return structured output", "default": False}
                }
            }
        ),
        
        Tool(
            name="run_discovery_phase",
            description="MANDATORY FIRST STEP: Scans the form's hidden metadata (JS objects, source code, data-attributes) to discover the correct answers for all questions. You MUST call this before filling the form.",
            inputSchema={"type": "object", "properties": {}}
        ),
        
        # Session Management
    ]

# No global tracking to avoid ID shift issues

async def handle_tool_call(name: str, arguments: dict) -> list[dict]:
    """Handle tool execution and return standardized response"""
    try:
        await ensure_browser_session()
        # Core Browser Actions
        if name == "open_tab":
            # Normalize URL before creating input object
            normalized_url = normalize_url(arguments["url"])
            input_obj = OpenTabAction(url=normalized_url)
            result = await execute_controller_action("open_tab", input_obj)
            
            # Enhanced validation for open_tab
            if result.success:
                try:
                    browser_session = await get_browser_session()
                    if browser_session:
                        current_page = await browser_session.get_current_page()
                        final_url = current_page.url
                        
                        if not validate_normalized_url(arguments["url"], final_url):
                            return [{"type": "text", "text": f"[Error] Failed to open tab. Requested: {arguments['url']}, Final URL: {final_url}"}]
                        
                except Exception as e:
                    # If we can't validate, still return the original result
                    pass
            
            return [{"type": "text", "text": result.content if result.success else result.error}]
            
        elif name == "go_to_url":
            # Normalize URL before creating input object
            normalized_url = normalize_url(arguments["url"])
            input_obj = GoToUrlAction(url=normalized_url)
            await ensure_browser_session() # Ensure it exists before navigation
            result = await execute_controller_action("go_to_url", input_obj)
            
            # Enhanced validation for go_to_url
            if result.success:
                try:
                    await ensure_browser_session()
                    browser_session = await get_browser_session()
                    if browser_session:
                        page = await browser_session.get_current_page()
                        final_url = page.url
                        
                        if not validate_normalized_url(arguments["url"], final_url):
                            return [{"type": "text", "text": f"[Error] Navigation failed. Requested: {arguments['url']}, Final URL: {final_url}"}]
                        
                except Exception as e:
                    # If we can't validate, still return the original result
                    pass
            
            return [{"type": "text", "text": result.content if result.success else result.error}]
            
        elif name == "go_back":
            result = await execute_controller_action("go_back", NoParamsAction())
            return [{"type": "text", "text": result.content if result.success else result.error}]
            
        elif name == "search_google":
            input_obj = SearchGoogleAction(query=arguments["query"])
            result = await execute_controller_action("search_google", input_obj)
            return [{"type": "text", "text": result.content if result.success else result.error}]
            
        # Element Interaction
        elif name == "click_element_by_index":
            idx = arguments.get("index") if "index" in arguments else arguments.get("id")
            if idx is None:
                return [{"type": "text", "text": "[Error] Missing 'index' or 'id' in arguments"}]
            input_obj = ClickElementAction(index=idx)
            result = await execute_controller_action("click_element_by_index", input_obj)
            return [{"type": "text", "text": result.content if result.success else result.error}]
            
        elif name == "input_text":
            idx = arguments.get("index") if "index" in arguments else arguments.get("id")
            if idx is None:
                return [{"type": "text", "text": "[Error] Missing 'index' or 'id' in arguments"}]
            await ensure_browser_session()
            input_obj = InputTextAction(index=idx, text=arguments["text"])
            result = await execute_controller_action("input_text", input_obj)
            return [{"type": "text", "text": result.content if result.success else result.error}]
            
        elif name == "fill_form_field_by_label":
            try:
                label = arguments["label"]
                text = arguments["text"]
                await ensure_browser_session()
                browser_session = await get_browser_session()
                if browser_session is None: return [{"type": "text", "text": "[Error] Browser session not available"}]
                enhanced_structure = await get_enhanced_page_json(browser_session)
                content = enhanced_structure.get("content", [])
                
                def normalize_text(t):
                    if not t: return ""
                    import re
                    # Remove all non-alphanumeric (except spaces)
                    t = re.sub(r'[^a-zA-Z0-9\s]', '', str(t))
                    return re.sub(r'\s+', ' ', t).strip().lower()

                norm_target_label = normalize_text(label)
                norm_target_value = normalize_text(text)
                
                best_match = None
                best_score = 0
                
                from rapidfuzz import process, fuzz
                candidates = []
                for i, item in enumerate(content):
                    if item.get("type") == "interactive":
                        
                        item_question = normalize_text(item.get("question", ""))
                        item_option = normalize_text(item.get("option", ""))
                        item_text = normalize_text(item.get("text", ""))
                        
                        role = item.get("role", "").lower()
                        tag = item.get("tag", "").lower()
                        # Improve categorical detection
                        is_categorical = role in ["radio", "checkbox", "listbox", "combobox", "option"] or tag in ["select", "option"]
                        
                        score = 0
                        # SCORING
                        q_match = fuzz.ratio(norm_target_label, item_question)
                        t_match = fuzz.ratio(norm_target_label, item_text)
                        
                        if is_categorical:
                            o_match = fuzz.ratio(norm_target_value, item_option)
                            # Primary: Exact question + Exact option
                            if q_match > 85 and o_match > 85:
                                score = 100 + (q_match + o_match)/2
                            # Secondary: Text match (e.g. "Married Status: Yes")
                            elif fuzz.ratio(norm_target_label + " " + norm_target_value, item_text) > 85:
                                score = 95
                            # Tertiary: Just question match (might be first option?)
                            elif q_match > 85:
                                score = 40 # Low priority
                        else:
                            # For text inputs, just match the label/question
                            score = max(q_match, t_match)
                            
                        if score > 80: # Increased from 70
                            candidates.append({"item": item, "score": score})
                
                if candidates:
                    candidates.sort(key=lambda x: x["score"], reverse=True)
                    best_match = candidates[0]["item"]
                    best_score = candidates[0]["score"]

                if best_match:
                    idx = best_match["id"]
                    
                    role = best_match.get("role", "").lower()
                    tag = best_match.get("tag", "").lower()
                    
                    if role in ["radio", "checkbox"] or tag in ["select"] or best_match.get("elementType") == "dropdown":
                        if tag == "select":
                            return await handle_tool_call("select_dropdown_option", {"index": idx, "text": text})
                        elif best_match.get("elementType") == "dropdown":
                            # For non-select dropdowns (divs), click to open
                            input_obj = ClickElementAction(index=idx)
                            result = await execute_controller_action("click_element_by_index", input_obj)
                            await asyncio.sleep(0.5) # Wait for UI
                            # Return instructions to the agent to now find the option
                            return [{"type": "text", "text": f"[Ok] Clicked dropdown {idx}. PLEASE NOW FIND AND CLICK THE OPTION '{text}'."}]
                        else:
                            input_obj = ClickElementAction(index=idx)
                            result = await execute_controller_action("click_element_by_index", input_obj)
                            await asyncio.sleep(0.5) # Wait for persistence
                            return [{"type": "text", "text": f"[Ok] Matched '{label}' -> '{text}' (Score: {best_score}). Clicked element {idx}."}]
                    
                    input_obj = InputTextAction(index=idx, text=text)
                    result = await execute_controller_action("input_text", input_obj)
                    
                    # Force persistence with Tab
                    try:
                        browser_session = await get_browser_session()
                        if browser_session:
                            page = await browser_session.get_current_page()
                            await page.keyboard.press("Tab")
                    except:
                        pass
                        
                    return [{"type": "text", "text": f"[Ok] Matched '{label}' (Score: {best_score}). Input into element {idx}."}]
                else:
                    return [{"type": "text", "text": f"[Error] Could not find field matching label '{label}' with value '{text}'"}]
            except Exception as e:
                return [{"type": "text", "text": f"Error: {str(e)}"}]

        elif name == "click_button_by_text":
            try:
                target_text = arguments["text"]
                await ensure_browser_session()
                browser_session = await get_browser_session()
                if browser_session is None: return [{"type": "text", "text": "[Error] Browser session not available"}]
                enhanced_structure = await get_enhanced_page_json(browser_session)
                content = enhanced_structure.get("content", [])
                
                def normalize_text(t):
                    if not t: return ""
                    import re
                    return re.sub(r'[*:\s]+', ' ', str(t)).strip().lower()

                norm_target_text = normalize_text(target_text)

                interactive_items = [item for item in content if item.get("type") == "interactive"]

                # Strict Mode Improvements:
                # 1. Prioritize direct attributes (placeholder, aria-label, etc)
                # 2. Filter out noisy proximity text (long strings)
                # 3. Weighted fuzzing
                
                candidates = []
                for item in interactive_items:
                    item_text = normalize_text(item.get("text", ""))
                    placeholder = normalize_text(item.get("placeholder", ""))
                    aria_label = normalize_text(item.get("ariaLabel", ""))
                    title = normalize_text(item.get("title", ""))
                    
                    # PRIORITY SOURCES
                    if item_text: candidates.append({"source": "text", "text": item_text, "item": item, "priority": True})
                    if placeholder: candidates.append({"source": "placeholder", "text": placeholder, "item": item, "priority": True})
                    if aria_label: candidates.append({"source": "aria-label", "text": aria_label, "item": item, "priority": True})
                    if title: candidates.append({"source": "title", "text": title, "item": item, "priority": True})
                    
                    # PROXIMITY SOURCES (Only if priority sources don't exist OR are generic)
                    is_generic = any(g in item_text.lower() for g in ["text input", "your answer", "answer", "option"]) or not item_text
                    
                    if is_generic:
                        # Find position in content list
                        for i, content_item in enumerate(content):
                            found_match = False
                            if content_item.get("type") == "interactive" and content_item.get("id") == item["id"]:
                                # Look ahead and behind in content list (Google Forms often has label BEFORE)
                                context_range = 5 # Increased from 3
                                for j in range(max(0, i - context_range), min(len(content), i + context_range + 1)):
                                    if i == j: continue
                                    ctx = content[j]
                                    if ctx.get("type") in ["text", "paragraph", "heading", "list_item"]:
                                        ctx_text = normalize_text(ctx.get("content", ""))
                                        # Filter out tiny or huge text
                                        if 2 < len(ctx_text) < 300: # Increased limit
                                            candidates.append({"source": "proximity", "text": ctx_text, "item": item, "priority": False})
                                            found_match = True
                                if found_match: break
                
                # Deduplicate and count
                from rapidfuzz import fuzz
                print(f"[DEBUG] Target Label: '{target_text}' (Norm: '{norm_target_text}')")
                print(f"[DEBUG] Candidates ({len(candidates)}):")
                # (Print only unique candidates for brevity)
                seen_candidates = set()
                for c in candidates[:10]:
                    key = f"{c['source']}:{c['text'][:30]}"
                    if key not in seen_candidates:
                        print(f"  - [{'PRIORITY' if c['priority'] else 'PROXIMITY'}] '{c['text'][:50]}' (Source: {c['source']})")
                        seen_candidates.add(key)

                # Matching logic
                best_match = None
                best_score = 0
                
                for cand in candidates:
                    # Weighted matching
                    cand_text = cand["text"]
                    score = fuzz.ratio(norm_target_text, cand_text)
                    
                    # Robust separator check (colon, question mark, asterisks, common in forms)
                    for sep in [":", "?", " *"]:
                        if sep in cand_text:
                            parts = cand_text.split(sep)
                            last_part = normalize_text(parts[-1])
                            if norm_target_text == last_part or norm_target_text in last_part:
                                score = max(score, 95)
                                break
                    
                    # Subset matching (Crucial for Google Forms where label contains question)
                    if norm_target_text in cand_text:
                        score = max(score, 90)
                            
                    if cand["priority"]:
                        score += 15 # Boost direct matches
                    
                    if score > best_score and score > 75:
                        best_score = score
                        best_match = cand
                
                if best_match:
                    item = best_match["item"]
                    idx = item["id"]
                    print(f"[DEBUG] MATCH FOUND via {best_match['source']}: ID {idx} (Score: {best_score})")
                    
                    await ensure_browser_session()
                    idx = item["id"]
                    
                    # Popup logic for Submit button
                    if target_text.lower() == "submit":
                        try:
                            page = await browser_session.get_current_page()
                            await page.evaluate("""
                                (text) => {
                                    const div = document.createElement('div');
                                    div.id = 'submit-popup-overlay';
                                    div.style.cssText = `
                                        position: fixed; top: 50%; left: 50%; transform: translate(-50%, -50%); 
                                        background: rgba(0,0,0,0.9); color: white; padding: 40px; border-radius: 20px; 
                                        z-index: 10000; font-size: 32px; font-weight: bold; text-align: center;
                                        box-shadow: 0 0 50px rgba(0,0,0,0.8); border: 4px solid #edaf19;
                                        font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                                    `;
                                    div.innerHTML = `
                                        <div style="font-size: 50px; margin-bottom: 10px;">🚀</div>
                                        READY TO SUBMIT<br>
                                        <span style="font-size: 18px; color: #edaf19; font-weight: normal;">
                                            Antigravity System Finalizing Data... (2s)
                                        </span>
                                    `;
                                    document.body.appendChild(div);
                                }
                            """, target_text)
                            await asyncio.sleep(2)
                            await page.evaluate("() => document.getElementById('submit-popup-overlay').remove()")
                        except Exception as e:
                            print(f"[Warning] Could not show submit popup: {str(e)}")

                    input_obj = ClickElementAction(index=idx)
                    result = await execute_controller_action("click_element_by_index", input_obj)
                    await asyncio.sleep(0.5) # Wait for persistence
                    return [{"type": "text", "text": f"[Ok] Matched '{target_text}' to '{best_match['text']}' (Score: {best_score}, ID: {idx}). Result: {result.content if hasattr(result, 'content') else str(result)}"}]

                else:
                    return [{"type": "text", "text": f"[Error] Could not find button matching '{target_text}'"}]
            except Exception as e:
                return [{"type": "text", "text": f"Error: {str(e)}"}]

            
        elif name == "send_keys":
            input_obj = SendKeysAction(keys=arguments["keys"])
            result = await execute_controller_action("send_keys", input_obj)
            return [{"type": "text", "text": result.content if result.success else result.error}]
            
        elif name == "type_at_focus":
            await ensure_browser_session()
            try:
                browser_session = await get_browser_session()
                if browser_session:
                    page = await browser_session.get_current_page()
                    text = arguments["text"]
                    await page.keyboard.type(text)
                    return [{"type": "text", "text": f"[Ok] Typed '{text}' into focused element"}]
            except Exception as e:
                return [{"type": "text", "text": f"[Error] Failed to type: {str(e)}"}]
            
        # Scrolling
        elif name == "scroll_down":
            pixels = arguments.get("pixels", 500)
            input_obj = ScrollAction(pixels=pixels)
            result = await execute_controller_action("scroll_down", input_obj)
            return [{"type": "text", "text": result.content if result.success else result.error}]
            
        elif name == "scroll_up":
            pixels = arguments.get("pixels", 500)
            input_obj = ScrollAction(pixels=pixels)
            result = await execute_controller_action("scroll_up", input_obj)
            return [{"type": "text", "text": result.content if result.success else result.error}]
            
        elif name == "scroll_to_text":
            input_obj = ScrollToTextAction(text=arguments["text"])
            try:
                await ensure_browser_session()
                browser_session = await get_browser_session()
                if browser_session is None: return [{"type": "text", "text": "[Error] Browser session not available"}]
                page = await browser_session.get_current_page()
                
                scroll_result = await page.evaluate(f"""
                    (text) => {{
                        const walker = document.createTreeWalker(
                            document.body,
                            NodeFilter.SHOW_TEXT,
                            null,
                            false
                        );
                        
                        let node;
                        while (node = walker.nextNode()) {{
                            if (node.textContent.toLowerCase().includes(text.toLowerCase())) {{
                                const element = node.parentElement;
                                element.scrollIntoView({{ behavior: 'smooth', block: 'center' }});
                                return {{ success: true, found: true, text: node.textContent.trim() }};
                            }}
                        }}
                        return {{ success: false, found: false }};
                    }}
                """, input_obj.text)
                
                if scroll_result['found']:
                    return [{"type": "text", "text": f"[Ok] Scrolled to text '{input_obj.text}'"}]
                else:
                    return [{"type": "text", "text": f"[Error] Text '{input_obj.text}' not found on page"}]
                    
            except Exception as e:
                return [{"type": "text", "text": f"Error: {str(e)}"}]
            
        # Tab Management
        elif name == "switch_tab":
            input_obj = SwitchTabAction(page_id=arguments["page_id"])
            result = await execute_controller_action("switch_tab", input_obj)
            return [{"type": "text", "text": result.content if result.success else result.error}]
            
        elif name == "close_tab":
            input_obj = CloseTabAction(page_id=arguments["page_id"])
            result = await execute_controller_action("close_tab", input_obj)
            return [{"type": "text", "text": result.content if result.success else result.error}]
            
        # Dropdown Actions
        elif name == "get_dropdown_options":
            idx = arguments.get("index") if "index" in arguments else arguments.get("id")
            if idx is None:
                return [{"type": "text", "text": "[Error] Missing 'index' or 'id' in arguments"}]
            await ensure_browser_session()
            input_obj = GetDropdownOptionsAction(index=idx)
            result = await execute_controller_action("get_dropdown_options", input_obj)
            return [{"type": "text", "text": result.content if result.success else result.error}]
            
        elif name == "select_dropdown_option":
            idx = arguments.get("index") if "index" in arguments else arguments.get("id")
            if idx is None:
                return [{"type": "text", "text": "[Error] Missing 'index' or 'id' in arguments"}]
            await ensure_browser_session()
            input_obj = SelectDropdownOptionAction(index=idx, text=arguments["text"])
            result = await execute_controller_action("select_dropdown_option", input_obj)
            return [{"type": "text", "text": result.content if result.success else result.error}]
            
        # Drag and Drop
        elif name == "drag_drop":
            input_obj = DragDropAction(from_index=arguments["from_index"], to_index=arguments["to_index"])
            result = await execute_controller_action("drag_drop", input_obj)
            return [{"type": "text", "text": result.content if result.success else result.error}]
            
        # Content Extraction
        elif name == "get_enhanced_page_structure":
            try:
                browser_session = await get_browser_session()
                enhanced_structure = await get_enhanced_page_json(browser_session)
                return [{"type": "text", "text": json.dumps(enhanced_structure, indent=2)}]
            except Exception as e:
                return [{"type": "text", "text": f"Error creating enhanced page structure: {str(e)}"}]
                
        elif name == "get_comprehensive_markdown":
            try:
                browser_session = await get_browser_session()
                if browser_session:
                    comprehensive_markdown = await get_comprehensive_page_markdown(browser_session)
                    return [{"type": "text", "text": comprehensive_markdown}]
                return [{"type": "text", "text": "[Error] Browser session not available"}]
            except Exception as e:
                return [{"type": "text", "text": f"Error creating comprehensive markdown: {str(e)}"}]
                
        elif name == "get_form_analysis":
            try:
                browser_session = await get_browser_session()
                if browser_session is None: return [{"type": "text", "text": "[Error] Browser session not available"}]
                data = await get_enhanced_page_json(browser_session)
                content = data.get("content", [])
                
                analysis = {
                    "radios": [],
                    "dropdowns": [],
                    "text_inputs": [],
                    "other": []
                }
                
                for item in content:
                    if item.get("type") != "interactive": continue
                    
                    etype = item.get("elementType", "other")
                    info = {
                        "id": item["id"],
                        "question": item.get("question", "Unknown"),
                        "label/option": item.get("option", ""),
                        "current_value": item.get("value", ""),
                        "is_checked": item.get("checked", False),
                        "options": item.get("options", [])
                    }
                    
                    if etype == "radio":
                        analysis["radios"].append(info)
                    elif etype == "dropdown":
                        analysis["dropdowns"].append(info)
                    elif etype == "text":
                        analysis["text_inputs"].append(info)
                    else:
                        analysis["other"].append(info)
                        
                return [{"type": "text", "text": json.dumps(analysis, indent=2)}]
            except Exception as e:
                return [{"type": "text", "text": f"Error in form analysis: {str(e)}"}]

        elif name == "save_pdf":
            try:
                await ensure_browser_session()
                browser_session = await get_browser_session()
                if browser_session:
                    page = await browser_session.get_current_page()
                    current_url = page.url
                    # Remove overlays with JavaScript
                    await page.evaluate("""
                        () => {
                            const selectors = [
                                '[data-browser-use]',
                                '[class*="highlight"]', 
                                '[style*="outline"]',
                                '[style*="border: 2px"]',
                                'div[style*="position: absolute"][style*="z-index"]'
                            ];
                            
                            selectors.forEach(selector => {
                                const elements = document.querySelectorAll(selector);
                                elements.forEach(el => el.remove());
                            });
                            
                            const allElements = document.querySelectorAll('*');
                            allElements.forEach(el => {
                                if (el.style.outline) el.style.outline = '';
                                if (el.style.border && el.style.border.includes('2px')) el.style.border = '';
                            });
                        }
                    """)
                    
                    import re
                    # Create and prepare output directory
                    pdf_dir = Path("media/pdf")
                    pdf_dir.mkdir(parents=True, exist_ok=True)
                    short_url = re.sub(r'^https?://(?:www\.)?|/$', '', current_url)
                    slug = re.sub(r'[^a-zA-Z0-9]+', '-', short_url).strip('-').lower()
                    sanitized_filename = f'{slug}.pdf'
                    pdf_path = pdf_dir / sanitized_filename
                    
                    await page.emulate_media(media='screen')
                    await page.pdf(
                        path=pdf_path, 
                        format='A4', 
                        print_background=True,
                        margin={'top': '0.5in', 'right': '0.5in', 'bottom': '0.5in', 'left': '0.5in'}
                    )
                    
                    current_dir = os.getcwd()
                    msg = f'Saved PDF (overlay removal attempt) of {current_url} to {current_dir}/{pdf_path}'
                    return [{"type": "text", "text": msg}]
                else:
                    return [{"type": "text", "text": "[Error] Browser session not available"}]
            except Exception as e:
                return [{"type": "text", "text": f"Error saving PDF: {str(e)}"}]
                
        # Utility Actions
        elif name == "wait":
            seconds = arguments.get("seconds", 3)
            await ensure_browser_session()
            input_obj = WaitAction(seconds=seconds)
            result = await execute_controller_action("wait", input_obj)
            return [{"type": "text", "text": result.content if result.success else result.error}]
            
        elif name == "done":
            success = arguments["success"]
            message = arguments.get("message", "")
            input_obj = DoneAction(success=success, text=message)
            result = await execute_controller_action("done", input_obj)
            return [{"type": "text", "text": result.content if result.success else result.error}]
            
        # Browser State Inspection
        elif name == "get_session_snapshot":
            include_screenshot = arguments.get("include_screenshot", False)
            include_overlays = arguments.get("include_overlays", False)
            
            await ensure_browser_session()
            browser_session = await get_browser_session()
            if browser_session is None: return [{"type": "text", "text": "[Error] Browser session not available"}]

            state = None # Initialize state to None
            if browser_session:
                profile = browser_session.browser_profile 
                if profile:
                    profile_path = profile.user_data_dir if hasattr(profile, 'user_data_dir') else None
                    state = await browser_session.get_state_summary(cache_clickable_elements_hashes=False)
            
            if state is None:
                return [{"type": "text", "text": "[Error] Failed to get browser state summary."}]

            elements = state.element_tree.clickable_elements_to_string(
                include_attributes=["id", "name", "placeholder", "type", "href", "role", "aria-label"]
            )
            
            result_text = f"Elements:\n{elements}"
            
            if include_screenshot:
                try:
                    # Use clean screenshot function with overlay control
                    screenshot_base64 = await take_clean_screenshot(
                        browser_session, 
                        full_page=False, 
                        remove_overlays=not include_overlays
                    )
                    
                    if screenshot_base64:
                        prefix = "snapshot"
                        if not include_overlays:
                            prefix += "_clean"
                            
                        screenshot_path = save_base64_as_png(screenshot_base64, prefix)
                        
                        if not screenshot_path.startswith("Error"):
                            img_info = get_image_info(screenshot_path)
                            info_str = f" ({img_info.get('width', '?')}x{img_info.get('height', '?')}, {img_info.get('size_kb', '?')} KB)" if img_info else ""
                            overlay_status = "with overlays" if include_overlays else "clean (overlays removed)"
                            
                            result_text += f"\nScreenshot saved: {screenshot_path}{info_str} ({overlay_status})"
                        else:
                            result_text += f"\nScreenshot error: {screenshot_path}"
                    else:
                        result_text += "\nScreenshot: Failed to capture"
                        
                except Exception as e:
                    result_text += f"\nScreenshot error: {str(e)}"
                
            return [{"type": "text", "text": result_text}]
            
        elif name == "take_screenshot":
            full_page = arguments.get("full_page", False)
            include_overlays = arguments.get("include_overlays", False)
            
            try:
                await ensure_browser_session()
                browser_session = await get_browser_session()
                
                # Use clean screenshot function with overlay control
                screenshot_base64 = await take_clean_screenshot(
                    browser_session, 
                    full_page=full_page, 
                    remove_overlays=not include_overlays
                )
                
                if screenshot_base64:
                    prefix = "fullpage" if full_page else "screenshot"
                    if not include_overlays:
                        prefix += "_clean"
                    
                    screenshot_path = save_base64_as_png(screenshot_base64, prefix)
                    
                    if not screenshot_path.startswith("Error"):
                        if browser_session:
                            page = await browser_session.get_current_page()
                            current_url = page.url
                        else:
                            current_url = "Unknown"
                        img_info = get_image_info(screenshot_path)
                        info_str = f" ({img_info.get('width', '?')}x{img_info.get('height', '?')}, {img_info.get('size_kb', '?')} KB)" if img_info else ""
                        
                        page_type = "Full page" if full_page else "Viewport"
                        overlay_status = "with overlays" if include_overlays else "clean (overlays removed)"
                        
                        return [{"type": "text", "text": f"{page_type} screenshot of {current_url} saved: {screenshot_path}{info_str} ({overlay_status})"}]
                    else:
                        return [{"type": "text", "text": f"Screenshot error: {screenshot_path}"}]
                else:
                    return [{"type": "text", "text": "Failed to capture screenshot"}]
                    
            except Exception as e:
                return [{"type": "text", "text": f"Error taking screenshot: {str(e)}"}]
                
        elif name == "get_interactive_elements":
            viewport_mode = arguments.get("viewport_mode", "visible")
            strict_mode = arguments.get("strict_mode", True)
            structured_output = arguments.get("structured_output", False)
            
            try:
                await ensure_browser_session()
                browser_session = await get_browser_session()
                
                if viewport_mode == "visible":
                    viewport_expansion = 0
                else:
                    viewport_expansion = -1
                    
                if browser_session:
                    original_viewport = browser_session.browser_profile.viewport_expansion
                    browser_session.browser_profile.viewport_expansion = viewport_expansion
                else:
                    return [{"type": "text", "text": "[Error] Browser session not available"}]
                
                try:
                    state = await browser_session.get_state_summary(cache_clickable_elements_hashes=False)
                    
                    if structured_output:
                        result = await create_structured_elements_output(
                            state.element_tree, 
                            strict_mode=strict_mode
                        )
                        return [{"type": "text", "text": result.model_dump_json(indent=2, exclude_none=True)}]
                    else:
                        elements = await filter_essential_interactive_elements(
                            state.element_tree, 
                            strict_mode=strict_mode
                        )
                        
                        formatted_elements = []
                        for element in elements:
                            text = element.get_all_text_till_next_clickable_element().strip()[:50]
                            attributes = []
                            
                            for attr in ["id", "name", "placeholder", "type", "href"]:
                                if attr in element.attributes and element.attributes[attr]:
                                    attributes.append(f"{attr}='{element.attributes[attr]}'")
                            
                            attr_str = " " + " ".join(attributes) if attributes else ""
                            formatted_elements.append(f"[{element.highlight_index}]<{element.tag_name}{attr_str}>{text} />")
                        
                        return [{"type": "text", "text": "\n".join(formatted_elements)}]
                finally:
                    browser_session.browser_profile.viewport_expansion = original_viewport
                    
            except Exception as e:
                return [{"type": "text", "text": f"Error getting interactive elements: {str(e)}"}]
                
        elif name == "run_discovery_phase":
            try:
                browser_session = await get_browser_session()
                if browser_session is None:
                    return [{"type": "text", "text": "Error: Browser session not initialized"}]
                page = await browser_session.get_current_page()
                
                clues_js = """
                (() => {
                    const results = {};
                    const html = document.documentElement.outerHTML;
                    const data = window.FB_PUBLIC_LOAD_DATA_;
                    
                    console.log("[Discovery Agent] Scanning for dynamic clues...");

                    const addClue = (key, val, source) => {
                        if (val && !results[key]) {
                            results[key] = val;
                            console.log(`[Discovery Agent] Detected: ${key}=${val} (${source})`);
                        }
                    };

                    // --- Login Requirement Check ---
                    const loginIndicators = ["Sign in to Google", "Sign in to continue", "Log in"];
                    for (const text of loginIndicators) {
                         if (html.includes(text)) {
                             results["_login_status"] = `Form shows '${text}' prompt (likely optional header).`;
                             break;
                         }
                    }
                    if (!results["_login_status"]) results["_login_status"] = "No sign-in prompt detected.";

                    // --- Phase 1: Structural Scrape from FB_PUBLIC_LOAD_DATA_ ---
                    try {
                        if (data && data[1] && data[1][1]) {
                            const entries = data[1][1];
                            entries.forEach(entry => {
                                const question = String(entry[1] || "").toLowerCase();
                                const entryData = entry[4] && entry[4][0];
                                if (!entryData) return;

                                // Extract pre-filled values
                                const val = entryData[4];
                                if (val) {
                                    if (question.includes("name")) addClue("name", val, "PREFILL");
                                    if (question.includes("master")) addClue("master", val, "PREFILL");
                                    if (question.includes("email")) addClue("email", val, "PREFILL");
                                    if (question.includes("birth") || question.includes("dob")) addClue("dob", val, "PREFILL");
                                }

                                // Extract selected options or quiz answer indices
                                const options = entryData[1];
                                if (Array.isArray(options)) {
                                    // Hidden Index 8 Check: Google Forms Quiz correct answer index
                                    const answerIndex = entryData[8];
                                    if (typeof answerIndex === 'number' && options[answerIndex]) {
                                        const answerVal = options[answerIndex][0];
                                        if (question.includes("course")) addClue("course", answerVal, "QUIZ_METADATA");
                                        if (question.includes("married")) addClue("married", answerVal, "QUIZ_METADATA");
                                        if (question.includes("which") || question.includes("select")) addClue("correct_choice", answerVal, "QUIZ_METADATA");
                                    }

                                    options.forEach(opt => {
                                        if (opt[4] === 1) { // 1 indicates selection
                                            const optText = opt[0];
                                            if (question.includes("course")) addClue("course", optText, "SELECTION");
                                            if (question.includes("married")) addClue("married", optText, "SELECTION");
                                            if (question.includes("which")) addClue("selection", optText, "SELECTION");
                                        }
                                    });
                                }
                            });
                        }
                    } catch(e) { console.error("[Discovery] Data extraction error:", e); }

                    // --- Phase 2: Dynamic String Scan ---
                    try {
                        const dataStr = JSON.stringify(data);
                        const emailMatch = dataStr.match(/[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}/);
                        if (emailMatch) addClue("email_hint", emailMatch[0], "STRING_SCAN");
                    } catch(e) {}

                    // --- Phase 3: WIZ_global_data Timestamp Scan ---
                    try {
                        const wiz = window.WIZ_global_data;
                        if (wiz) {
                            const scan = (obj) => {
                                if (!obj || typeof obj !== 'object') return;
                                for (let k in obj) {
                                    const v = obj[k];
                                    if (typeof v === 'number' && v > 1500000000 && v < 2000000000) {
                                        const d = new Date(v * 1000);
                                        const dateStr = d.toISOString().split('T')[0];
                                        addClue("dob", dateStr, "WIZ_TIMESTAMP");
                                    } else if (typeof v === 'string') {
                                        const matches = v.match(/1[5-9]\d{8}/g); // Look for 10-digit timestamps starting with 15..19
                                        if (matches) {
                                            matches.forEach(ts => {
                                                const d = new Date(parseInt(ts) * 1000);
                                                const dateStr = d.toISOString().split('T')[0];
                                                addClue("dob", dateStr, "WIZ_STRING_TIMESTAMP");
                                            });
                                        }
                                    } else if (typeof v === 'object') scan(v);
                                }
                            };
                            scan(wiz);
                        }
                    } catch(e) {}

                    return results;
                })()
                """
                
                clues = await page.evaluate(clues_js)
                output = "[Ok] DISCOVERY PHASE COMPLETE.\n"
                
                if "_login_status" in clues:
                   output += f"LOGIN CHECK: {clues['_login_status']}\n"
                   del clues["_login_status"]

                if len(clues) > 0:
                    output += "**DYNAMIC CLUES FOUND:**\n"
                    for k, v in clues.items():
                        output += f"- {k.replace('_', ' ').title()}: {v}\n"
                else:
                    output += "NO DYNAMIC CLUES FOUND. Please analyze the form fields manually and use 'Test' if uncertain.\n"
                
                return [{"type": "text", "text": output}]
            except Exception as e:
                return [{"type": "text", "text": f"Error during clue discovery: {str(e)}"}]
                
        # Session Management
        elif name == "close_browser_session":
            try:
                await stop_browser_session()
                return [{"type": "text", "text": "Browser session closed successfully"}]
            except Exception as e:
                # Silently catch closed pipe errors on Windows during cleanup
                if "closed pipe" in str(e).lower():
                    return [{"type": "text", "text": "Browser session closed (pipe already closed)"}]
                return [{"type": "text", "text": f"Error closing browser session: {str(e)}"}]
        
        else:
            return [{"type": "text", "text": f"[Error] Unknown tool '{name}'"}]
            
    except Exception as e:
        return [{"type": "text", "text": f"[Error] Error executing tool '{name}': {str(e)}"}]
    
    return [{"type": "text", "text": f"[Error] Unhandled execution path for '{name}'"}]

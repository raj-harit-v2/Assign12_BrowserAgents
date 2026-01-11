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
        
        # Session Management
        Tool(
            name="close_browser_session",
            description="Close the browser session",
            inputSchema={"type": "object", "properties": {}}
        )
    ]

# Global tracking for unique IDs
matched_ids = set()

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
                    page = await browser_session.get_current_page()
                    final_url = page.url
                    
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
                        # Skip already matched IDs if they were successful
                        # (But allow retrying if it's the same label)
                        # if item["id"] in matched_ids: continue
                        
                        item_question = normalize_text(item.get("question", ""))
                        item_option = normalize_text(item.get("option", ""))
                        item_text = normalize_text(item.get("text", ""))
                        
                        role = item.get("role", "").lower()
                        tag = item.get("tag", "").lower()
                        is_categorical = role in ["radio", "checkbox"] or tag in ["select"]
                        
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
                            
                        if score > 70:
                            candidates.append({"item": item, "score": score})
                
                if candidates:
                    candidates.sort(key=lambda x: x["score"], reverse=True)
                    best_match = candidates[0]["item"]
                    best_score = candidates[0]["score"]

                if best_match:
                    idx = best_match["id"]
                    matched_ids.add(idx)
                    
                    role = best_match.get("role", "").lower()
                    tag = best_match.get("tag", "").lower()
                    
                    if role in ["radio", "checkbox"] or tag in ["select"]:
                        if tag == "select":
                            return await handle_tool_call("select_dropdown_option", {"index": idx, "option": text})
                        else:
                            input_obj = ClickElementAction(index=idx)
                            result = await execute_controller_action("click_element_by_index", input_obj)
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
                    # Weighted matching: Priority sources get a boost
                    score = fuzz.ratio(norm_target_text, cand["text"])
                    if cand["priority"]:
                        score += 15 # Boost direct matches
                    else:
                        # If label is a subset of the candidate (common in Google Forms)
                        if norm_target_text in cand["text"]:
                            score = max(score, 90)
                    
                    if score > best_score and score > 70: # Lowered threshold slightly
                        best_score = score
                        best_match = cand
                
                if best_match:
                    item = best_match["item"]
                    idx = item["id"]
                    print(f"[DEBUG] MATCH FOUND via {best_match['source']}: ID {idx} (Score: {best_score})")
                    
                    await ensure_browser_session()
                    input_obj = ClickElementAction(index=idx)
                    result = await execute_controller_action("click_element_by_index", input_obj)
                    return [{"type": "text", "text": f"[Ok] Matched '{target_text}' to '{best_match['text']}' (Score: {best_score}, ID: {idx}). Result: {result.content}"}]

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
            browser_session = await get_browser_session()
            page = await browser_session.get_current_page()
            text = arguments["text"]
            try:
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
                if browser_session is None: return [{"type": "text", "text": "[Error] Browser session not available"}]
                comprehensive_markdown = await get_comprehensive_page_markdown(browser_session)
                return [{"type": "text", "text": comprehensive_markdown}]
            except Exception as e:
                return [{"type": "text", "text": f"Error creating comprehensive markdown: {str(e)}"}]
                
        elif name == "save_pdf":
            try:
                await ensure_browser_session()
                browser_session = await get_browser_session()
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
            state = await browser_session.get_state_summary(cache_clickable_elements_hashes=False)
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
                        page = await browser_session.get_current_page()
                        current_url = page.url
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
                    
                original_viewport = browser_session.browser_profile.viewport_expansion
                browser_session.browser_profile.viewport_expansion = viewport_expansion
                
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
                
        # Session Management
        elif name == "close_browser_session":
            try:
                await stop_browser_session()
                return [{"type": "text", "text": "Browser session closed successfully"}]
            except Exception as e:
                return [{"type": "text", "text": f"Error closing browser session: {str(e)}"}]
        
        else:
            return [{"type": "text", "text": f"[Error] Unknown tool '{name}'"}]
            
    except Exception as e:
        return [{"type": "text", "text": f"[Error] Error executing tool '{name}': {str(e)}"}]

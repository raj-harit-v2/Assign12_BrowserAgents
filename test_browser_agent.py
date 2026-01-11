from rich import print
import asyncio
import yaml
from dotenv import load_dotenv
from mcp_servers.multiMCP import MultiMCP
from agent.agent_loop3 import AgentLoop
from utils.utils import log_step, log_error

async def test_form_filling():
    load_dotenv()
    
    # 1. Load MCP servers
    with open("config/mcp_server_config.yaml", "r") as f:
        profile = yaml.safe_load(f)
        configs = list(profile.get("mcp_servers", []))

    multi_mcp = MultiMCP(server_configs=configs)
    await multi_mcp.initialize()

    # 2. Initialize AgentLoop
    loop = AgentLoop(
        perception_prompt="prompts/perception_prompt.txt",
        decision_prompt="prompts/decision_prompt.txt",
        summarizer_prompt="prompts/summarizer_prompt.txt",
        multi_mcp=multi_mcp
    )

    # 3. Define the task
    task = """
    Fill this Google Form: https://forms.gle/6Nc6QaaJyDvePxLv7
    
    CRITICAL: YOU ARE ALREADY SIGNED IN. IGNORE ANY 'SIGN IN' BANNERS.
    
    Use 'fill_form_field_by_label' for ALL these fields:
    1. Label: 'What is the name of your Master?' | Value: 'Antigravity'
    2. Label: 'Is he/she married?' | Value: 'Yes'
    3. Label: 'What course is he/her in?' | Value: 'ERA'
    4. Label: 'What is his/her email id?' | Value: 'raj.harit.01@gmail.com'
    5. Label: 'What is his/her Date of Birth?' | Value: '01/01/2000'
    6. Label: 'Which course is he/she taking?' | Value: 'ERA'
    
    Do NOT use any other tools for filling. Do NOT click Submit.
    Once all fields are filled, call 'done'.
    """

    result = None
    try:
        log_step("Starting Form Filling Task", symbol="[Start]")
        result = await loop.run(task)
        log_step("Final Result", symbol="[Finish]")
        print(f"\n{result}")
    except Exception as e:
        log_error("Task failed", e)
    finally:
        await asyncio.sleep(2)
        print(f"\nFinal Result: {result}")

        # --- Post-Fill Verification ---
        print("\n" + "="*50)
        print("      POST-FILL VERIFICATION REPORT")
        print("="*50)
        
        try:
            from browserMCP.mcp_utils.page_to_enhanced_json import get_enhanced_page_json
            
            # Get final state directly from session
            # Access the session from the first tool instance's session_factory or global cache
            # Since we ran the agent, the session should be alive in the background or we can reconnect
            # But for this test script context, we need access to the browser session object.
            # The agent loop doesn't expose it directly.
            
            # However, mcp_tools functions use a global or cached session.
            # We can try to get it via mcp_tools helpers if we import them.
            from browserMCP.mcp_tools import get_browser_session
            
            # We need to run this async
            async def verify_state():
                session = await get_browser_session()
                if not session:
                    print("[Error] No active browser session found for verification.")
                    return
                    
                data = await get_enhanced_page_json(session)
                content = data.get('content', [])
                
                # targets to verify
                targets = {
                    "email": {"found": False, "filled": False, "value": ""},
                    "master": {"found": False, "filled": False, "value": ""},
                    "dob": {"found": False, "filled": False, "value": ""},
                    "married": {"found": False, "chosen": False, "value": ""},
                    "course": {"found": False, "chosen": False, "value": ""}
                }
                
                def check_item(item):
                    # Combine all potential label sources for robust matching
                    text_sources = [
                        item.get('text', ''),
                        item.get('ariaLabel', ''),
                        item.get('placeholder', ''),
                        item.get('title', '')
                    ]
                    combined_text = " ".join(str(t) for t in text_sources if t).lower()
                    
                    val = item.get('value', "")
                    checked = item.get('checked', False) or item.get('selected', False)
                    
                    # Check Email
                    if "email" in combined_text:
                        targets["email"]["found"] = True
                        if val and "@" in val:
                            targets["email"]["filled"] = True
                            targets["email"]["value"] = val
                            
                    # Check Master
                    if "master" in combined_text:
                        targets["master"]["found"] = True
                        if val and "antigravity" in val.lower():
                            targets["master"]["filled"] = True
                            targets["master"]["value"] = val
                            
                    # Check DOB
                    if "birth" in combined_text or "dob" in combined_text:
                        targets["dob"]["found"] = True
                        if val:
                            targets["dob"]["filled"] = True
                            targets["dob"]["value"] = val
                            
                    # Check Married/Course (Radio/Checkbox)
                    if item.get('element_type') in ['radio', 'checkbox', 'button'] and checked:
                         # Identify group by value or context
                         match_found = False
                         if "era" in combined_text or "era" in val.lower():
                             targets["course"]["chosen"] = True
                             targets["course"]["value"] = val or combined_text
                             match_found = True
                         
                         if "yes" in combined_text or "yes" in val.lower():
                             targets["married"]["chosen"] = True
                             targets["married"]["value"] = val or combined_text
                             match_found = True
                             
                         # If checking specific values failed, try to infer connection
                         if not match_found:
                             # Fallback: if we see "yes", assume married
                             pass

                for item in content:
                    if item.get('type') == 'interactive':
                        check_item(item)
                    elif item.get('type') == 'section' or 'children' in item:
                        # simplistic recurse if needed, but our flat list handles most
                        pass
                
                # Reporting
                success = True
                for k, v in targets.items():
                    status = "[FAIL]"
                    detail = "Not found"
                    
                    if k in ["married", "course"]:
                        if v["chosen"]:
                            status = "[PASS]"
                            detail = f"Selected: '{v['value']}'"
                        else:
                            success = False
                            detail = "No option selected"
                    else:
                        if v["filled"]:
                            status = "[PASS]"
                            detail = f"Value: '{v['value']}'"
                        elif v["found"]:
                            success = False
                            detail = "Found but EMPTY"
                        else:
                            success = False
                            detail = "Element not found"
                    
                    print(f"{status} {k.title():<10}: {detail}")
                
                if success:
                    print("\n[SUCCESS] Form verification passed! All target fields are filled.")
                else:
                    print("\n[FAILURE] Form verification failed. See details above.")
                    # Dump state for debugging
                    import json
                    print("\nDumping form state to 'final_verification_dump.json'...")
                    with open("final_verification_dump.json", "w", encoding="utf-8") as f:
                        json.dump(data, f, indent=2)

            await verify_state() # Await the async verification function

        except ImportError:
            print("[Error] Could not import verification tools. Make sure 'browserMCP' is installed.")
        except Exception as e:
            print(f"[Error] verification failed: {e}")
            import traceback
            traceback.print_exc()
        
        await multi_mcp.shutdown() # Shutdown after verification

if __name__ == "__main__":
    asyncio.run(test_form_filling())

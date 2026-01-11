import subprocess
import os
import re
import sys
from collections import Counter

def run_diagnostic():
    print("[Start] Starting Self-Diagnostic Test...")
    print("Running test_browser_agent.py and capturing execution trace...\n")
    
    # Set environment variable for UTF-8 output if on Windows
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    
    # Run the test script
    process = subprocess.Popen(
        [sys.executable, "test_browser_agent.py"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env=env,
        bufsize=1
    )
    
    action_log = []
    
    # Regex patterns for parsing log_step output
    # Handle optional Rich tags [b]...[/b] and potential ANSI codes
    action_pattern = re.compile(r"Action:\s+(\w+)")
    result_pattern = re.compile(r"Result:\s+(.+)")
    
    current_action = None
    
    for line in iter(process.stdout.readline, ""):
        # Pring live output so user can see progress (stripping ANSI for safety if needed, but printing raw for now)
        print(line, end="")
        
        # Clean line for regex matching (remove ANSI codes and Rich tags)
        clean_line = re.sub(r'\[/?b\]', '', line)
        clean_line = re.sub(r'\x1b\[[0-9;]*m', '', clean_line)
        
        # Look for Results (they contain the actual action details)
        result_match = result_pattern.search(clean_line)
        if result_match:
            content = result_match.group(1).strip()
            
            # Pattern for input_text result:   Input <text> into index <index>
            if "Input" in content and "into index" in content:
                input_match = re.search(r"Input (.*?) into index ([a-zA-Z\d]+)", content)
                if input_match:
                    text = input_match.group(1)
                    idx = input_match.group(2)
                    action_log.append({"action": "input_text", "index": idx, "text": text})
            
            # Pattern for fill_form_field_by_label
            elif "Matched" in content and "to" in content:
                # [Ok] Matched 'Email' to 'What is your email' (ID: 5a). Result: ...
                semantic_match = re.search(r"Matched '(.*?)' to '(.*?)' \(ID: ([a-zA-Z\d]+)\)", content)
                if semantic_match:
                    label_req = semantic_match.group(1)
                    actual_label = semantic_match.group(2)
                    idx = semantic_match.group(3)
                    action_log.append({"action": "semantic_fill", "index": idx, "label_requested": label_req, "actual_label": actual_label})

            # Pattern for click result:   Clicked button with index <index>
            elif "Clicked" in content:
                click_match = re.search(r"index ([a-zA-Z\d]+)", content)
                if click_match:
                    idx = click_match.group(1)
                    action_log.append({"action": "click", "index": idx})
            
            # Pattern for dropdown result: [Refreshing]  Selected option '<text>' for index <index>
            elif "Selected option" in content:
                drop_match = re.search(r"option '(.*?)' for index ([a-zA-Z\d]+)", content)
                if drop_match:
                    text = drop_match.group(1)
                    idx = drop_match.group(2)
                    action_log.append({"action": "dropdown", "index": idx, "text": text})

    process.wait()
    
    print("\n" + "="*30)
    print("      DIAGNOSTIC REPORT")
    print("="*30)
    
    if not action_log:
        print("[Error] No interactive actions captured. Check test_browser_agent.py output.")
        return

    # Analyze refills
    # We group by the intent (text or logic)
    # Since indices change, we look for repeated text inputs
    input_texts = [a['text'] for a in action_log if a['action'] == 'input_text']
    refills = Counter(input_texts)
    
    print(f"Total Actions: {len(action_log)}")
    print(f"Total Text Inputs: {len(input_texts)}")
    
    redundant = False
    for text, count in refills.items():
        if count > 1:
            print(f"[Warning]  Element Refilled: '{text}' was entered {count} times.")
            redundant = True
            
    if not redundant:
        print("[Ok] No redundant field entries detected. All elements were filled unique times.")
    
    # Analyze clicks
    clicks = [a['index'] for a in action_log if a['action'] == 'click']
    click_counts = Counter(clicks)
    for idx, count in click_counts.items():
        if count > 2: # Clicking same thing more than twice might be a loop
            print(f"[Warning]  Repeated Click: Index {idx} was clicked {count} times.")

    print("\nDiagnostic complete.")

if __name__ == "__main__":
    run_diagnostic()

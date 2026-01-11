import os
import re

def remove_unicode(text):
    # Mapping of common emojis to text
    mapping = {
        '[Error]': '[Error]',
        '[Ok]': '[Ok]',
        '[Warning]': '[Warning]',
        '[Start]': '[Start]',
        '[Finish]': '[Finish]',
        '[Refreshing]': '[Refreshing]',
        '[Eye]': '[Eye]',
        '[Viewport]': '[Viewport]',
        '[Stopped]': '[Stopped]',
        '[Browser]': '[Browser]',
        '[Forbidden]': '[Forbidden]',
        '->': '->',
        '=': '=',
        'f': 'f',
        'o': 'o',
        'a': 'a',
        'Y': 'Y',
        'G': 'G',
        'i': 'i',
        '?': '?',
        'n': 'n',
        ' ': ' ',
        'A': 'A',
        'i': 'i',
        '?': '?',
        'G': 'G',
        'L': 'L',
        'a': 'a',
        'i': 'i',
        'o': 'o',
        'a': 'a',
        'Y': 'Y',
        'G': 'G',
        'i': 'i',
        '?': '?',
        'n': 'n',
        ' ': ' ',
        'A': 'A',
        'i': 'i',
        '2': '2',
        '3': '3',
        'pi': 'pi',
        'S': 'S',
        'inf': 'inf',
        '+/-': '+/-',
    }
    
    for char, replacement in mapping.items():
        text = text.replace(char, replacement)
    
    # Remove any remaining non-ASCII characters
    return text.encode('ascii', 'ignore').decode('ascii')

def process_file(file_path):
    encodings = ['utf-8', 'utf-16', 'utf-16-le', 'latin-1']
    content = None
    for enc in encodings:
        try:
            with open(file_path, 'r', encoding=enc) as f:
                content = f.read()
            break
        except Exception:
            continue
    
    if content is not None:
        new_content = remove_unicode(content)
        if new_content != content:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(new_content)
            print(f"Cleaned: {file_path}")

def process_directory(directory, recursive=True):
    for root, dirs, files in os.walk(directory):
        for file in files:
            if file.endswith(('.py', '.js', '.md', '.txt', '.log', '.toml')):
                file_path = os.path.join(root, file)
                process_file(file_path)
        if not recursive:
            break

if __name__ == "__main__":
    # Current directory (not recursive to avoid .git or large data dirs)
    process_directory(".", recursive=False)
    # Specified directories
    process_directory("browserMCP")
    process_directory("agent")
    process_directory("utils")
    process_directory("config")

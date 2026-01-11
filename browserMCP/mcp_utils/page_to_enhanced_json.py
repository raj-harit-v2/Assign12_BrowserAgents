import json
from typing import Dict, List, Any, Optional
import asyncio

async def get_enhanced_page_json(browser_session) -> Dict[str, Any]:
    """
    ULTIMATE structure extraction for Google Forms.
    Uses XPath mapping from browser-use to DOM elements for 100% ID accuracy.
    """
    page = await browser_session.get_current_page()
    
    # Force a state summary to refresh highlights and get the tree
    state = await browser_session.get_state_summary(cache_clickable_elements_hashes=False)
    
    # 1. Recursive helper to extract all interactives with their xpaths and IDs
    interactive_data = []
    def extract_interactives(node):
        if hasattr(node, 'highlight_index') and node.highlight_index is not None:
            # Get the best possible xpath or selector
            xpath = getattr(node, 'xpath', None)
            if xpath:
                interactive_data.append({
                    'id': node.highlight_index,
                    'xpath': xpath
                })
        
        # Recurse children
        children = getattr(node, 'children', [])
        for child in children:
            extract_interactives(child)
            
    if hasattr(state, 'element_tree'):
        extract_interactives(state.element_tree)

    # 2. Inject script to extract structure using the provided xpaths
    # We pass the interactive_data list to the script
    result = await page.evaluate("""
        (interactives) => {
            const nodes = [];
            const idToData = {};
            
            // Helper to find element by XPath
            function getElementByXpath(path) {
                return document.evaluate(path, document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue;
            }

            // Process all mapped interactives
            for (const item of interactives) {
                const elem = getElementByXpath(item.xpath);
                if (!elem) continue;
                
                const rect = elem.getBoundingClientRect();
                if (rect.width <= 0 || rect.height <= 0) continue;
                
                // Identify Question Block (Google Forms specific)
                let questionText = '';
                const container = elem.closest('.Qr7Oae, [role="listitem"], .geS5ce');
                if (container) {
                    questionText = container.querySelector('.M7eMe, [role="heading"], .ahS7Le')?.textContent?.trim() || '';
                }
                
                // Identify Option (for radio/checkbox)
                let optionText = '';
                const role = elem.getAttribute('role')?.toLowerCase() || '';
                const tag = elem.tagName.toLowerCase();
                const type = elem.type?.toLowerCase() || '';
                
                if (role === 'radio' || role === 'checkbox' || type === 'radio' || type === 'checkbox') {
                    const optContainer = elem.closest('.SGv7S, .ncT58c, .L_S39c, .uV93sc, .m2W79d');
                    if (optContainer) {
                         optionText = optContainer.textContent.trim();
                         if (questionText && optionText.includes(questionText)) {
                             optionText = optionText.replace(questionText, '').trim();
                         }
                    }
                }

                nodes.push({
                    type: 'interactive',
                    id: item.id,
                    question: questionText,
                    option: optionText,
                    tag: tag,
                    role: role,
                    text: questionText + (optionText ? ': ' + optionText : ''),
                    x: Math.round(rect.x),
                    y: Math.round(rect.y)
                });
            }
            
            // Add important text nodes for context (Reading order)
            const allText = document.querySelectorAll('h1,h2,h3,h4,p, .M7eMe');
            allText.forEach(elem => {
                const text = elem.innerText.trim();
                if (text.length < 5) return;
                const rect = elem.getBoundingClientRect();
                if (rect.width <= 0 || rect.height <= 0) return;
                
                nodes.push({
                    type: 'text',
                    content: text,
                    x: Math.round(rect.x),
                    y: Math.round(rect.y)
                });
            });

            // Re-sort by reading order
            nodes.sort((a, b) => {
                if (Math.abs(a.y - b.y) < 20) return a.x - b.x;
                return a.y - b.y;
            });
            
            return nodes;
        }
    """, interactive_data)

    return {
        "content": result,
        "page_structure": {"total_interactive_elements": len(interactive_data)}
    }

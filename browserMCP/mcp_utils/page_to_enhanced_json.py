import json
from typing import Dict, List, Any, Optional
import asyncio

async def get_enhanced_page_json(browser_session) -> Dict[str, Any]:
    """
    DEEP ANALYSIS structure extraction for forms.
    Identifies element types, groups options, and captures state.
    Special handling for Google Forms dropdowns and radios.
    """
    page = await browser_session.get_current_page()
    
    # 1. State summary to get tree and highlights of the WHOLE page
    original_viewport = browser_session.browser_profile.viewport_expansion
    browser_session.browser_profile.viewport_expansion = -1 # Expansion -1 = Whole page
    try:
        state = await browser_session.get_state_summary(cache_clickable_elements_hashes=False)
    finally:
        browser_session.browser_profile.viewport_expansion = original_viewport
    
    interactive_data = []
    def extract_interactives(node):
        if hasattr(node, 'highlight_index') and node.highlight_index is not None:
            xpath = getattr(node, 'xpath', None)
            if xpath:
                interactive_data.append({'id': node.highlight_index, 'xpath': xpath})
        
        for child in getattr(node, 'children', []):
            extract_interactives(child)
            
    if hasattr(state, 'element_tree'):
        extract_interactives(state.element_tree)

    # 2. Advanced Browser-side extraction
    result = await page.evaluate("""
        (interactives) => {
            const nodes = [];
            
            function getElementByXpath(path) {
                try {
                    return document.evaluate(path, document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue;
                } catch (e) { return null; }
            }

            for (const item of interactives) {
                const elem = getElementByXpath(item.xpath);
                if (!elem) continue;
                
                const rect = elem.getBoundingClientRect();
                if (rect.width <= 0 || rect.height <= 0) continue;
                
                // --- QUESTION EXTRACTION ---
                let questionText = '';
                // 1. Specific container classes (Google Forms)
                const container = elem.closest('.Qr7Oae, [role="listitem"], .geS5ce, .MocG8c, .ahS7Le, .ss-q-item');
                if (container) {
                    questionText = container.querySelector('[role="heading"], .M7eMe, .ahS7Le, .ss-q-title')?.textContent?.trim() || '';
                }
                
                // 2. Aria-labelledby fallback
                if (!questionText) {
                    const labelId = elem.getAttribute('aria-labelledby');
                    if (labelId) {
                        const lElem = document.getElementById(labelId);
                        if (lElem) questionText = lElem.textContent.trim();
                    }
                }
                
                // 3. Aria-label fallback
                if (!questionText) {
                    questionText = elem.getAttribute('aria-label') || '';
                }

                const role = elem.getAttribute('role')?.toLowerCase() || '';
                const tag = elem.tagName.toLowerCase();
                const type = elem.type?.toLowerCase() || '';
                
                let elementType = 'other';
                let options = [];
                let optionText = '';
                
                // --- CATEGORICAL ELEMENT IDENTIFICATION ---
                if (role === 'radio' || type === 'radio') {
                    elementType = 'radio';
                    // Find the text associated with THIS radio button
                    const optContainer = elem.closest('.SGv7S, .ncT58c, .L_S39c, .uV93sc, .m2W79d, label');
                    if (optContainer) {
                        optionText = optContainer.textContent.trim();
                        if (questionText && optionText.includes(questionText)) {
                            optionText = optionText.replace(questionText, '').trim();
                        }
                    } else {
                        // Sibling fallback
                        optionText = elem.nextElementSibling?.textContent?.trim() || elem.parentElement?.textContent?.trim() || '';
                    }
                } else if (role === 'checkbox' || type === 'checkbox') {
                    elementType = 'checkbox';
                } else if (tag === 'select' || role === 'listbox' || role === 'combobox' || elem.classList.contains('MocG8c')) {
                    elementType = 'dropdown';
                    if (tag === 'select') {
                        options = Array.from(elem.options).map(o => o.text);
                    } else {
                        // For Google Forms, the text inside is usually the current selection ("Choose")
                        // We also look for the textual content of the dropdown head
                        optionText = elem.querySelector('.vR77nd, .d97eue, .ry3kfa')?.textContent?.trim() || elem.textContent?.trim() || '';
                    }
                } else if (tag === 'input' || tag === 'textarea' || role === 'textbox') {
                    elementType = 'text';
                }

                // --- STATE EXTRACTION ---
                // Google Forms use aria-checked and aria-selected
                const checked = elem.checked || 
                                elem.getAttribute('aria-checked') === 'true' || 
                                elem.getAttribute('aria-selected') === 'true' ||
                                elem.classList.contains('isChecked');
                                
                const val = elem.value || elem.innerText || '';

                nodes.push({
                    type: 'interactive',
                    id: item.id,
                    elementType: elementType,
                    question: questionText || '',
                    option: optionText || '',
                    tag: tag,
                    role: role,
                    text: (questionText && optionText) ? (questionText + ': ' + optionText) : (questionText || optionText || ''),
                    ariaLabel: elem.getAttribute('aria-label') || '',
                    value: val || '',
                    checked: !!checked,
                    options: options,
                    x: Math.round(rect.x),
                    y: Math.round(rect.y)
                });
            }
            
            // Add static text nodes for additional structure (Google Forms headings/labels)
            const allText = document.querySelectorAll('h1,h2,h3,h4,p, .M7eMe, .ahS7Le, .MocG8c');
            allText.forEach(elem => {
                if (elem.children.length > 5) return; // Skip containers
                const text = elem.innerText.trim();
                if (text.length < 2) return;
                const rect = elem.getBoundingClientRect();
                if (rect.width <= 0 || rect.height <= 0) return;
                
                nodes.push({
                    type: 'text',
                    content: text,
                    x: Math.round(rect.x),
                    y: Math.round(rect.y)
                });
            });

            // Final sort by reading order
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

from playwright.sync_api import sync_playwright

selectors = [
    'div[role="textbox"][contenteditable="true"]',
    'textarea[name="prompt-textarea"]',
    'textarea[aria-label="Chat with ChatGPT"]',
    'textarea',
    'div[role="combobox"]',
    'textarea[placeholder="Ask anything"]',
]

with sync_playwright() as p:
    browser = p.chromium.connect_over_cdp('http://127.0.0.1:9222')
    context = browser.contexts[0]
    page = context.pages[0]
    print('page url:', page.url)
    for sel in selectors:
        locator = page.locator(sel)
        count = locator.count()
        visibles = [locator.nth(i).is_visible() for i in range(count)] if count else []
        print(sel, count, visibles)
    browser.close()

from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.connect_over_cdp('http://127.0.0.1:9222')
    page = browser.contexts[0].pages[0]
    print('page', page.url)
    buttons = page.locator('button')
    seen = set()
    for i in range(min(buttons.count(), 300)):
        b = buttons.nth(i)
        text = b.inner_text().strip()
        aria = b.get_attribute('aria-label')
        if any(k in (text or '').lower() for k in ['stop', 'send', 'regenerate', 'retry', 'submit']) or any(k in (aria or '').lower() for k in ['stop', 'send', 'regenerate', 'retry', 'submit']):
            key = (text, aria)
            if key not in seen:
                seen.add(key)
                print(i, repr(text), repr(aria), 'visible', b.is_visible())

    msg_nodes = page.locator('div.message, div[data-testid="message"]')
    print('message count', msg_nodes.count())
    for i in range(min(msg_nodes.count(), 20)):
        node = msg_nodes.nth(i)
        print('--- message', i, 'visible', node.is_visible())
        print(node.inner_text()[:200].replace('\n','\\n'))
    browser.close()

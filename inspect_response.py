from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.connect_over_cdp('http://127.0.0.1:9222')
    page = browser.contexts[0].pages[0]
    print('page', page.url)
    nodes = page.query_selector_all('div.markdown')
    print('nodes', len(nodes))
    for i, node in enumerate(nodes[-5:], start=max(0, len(nodes)-5)):
        print('--- node', i)
        text = node.inner_text()
        html = node.inner_html()
        print('text:', repr(text[:200]))
        print('html:', repr(html[:200]))
    browser.close()

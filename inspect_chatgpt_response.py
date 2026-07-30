from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.connect_over_cdp('http://127.0.0.1:9222')
    page = browser.contexts[0].pages[0]
    print('page url:', page.url)
    print('markdown count:', page.locator('div.markdown').count())
    for i in range(page.locator('div.markdown').count()):
        node = page.locator('div.markdown').nth(i)
        text = node.inner_text()
        print('--- node', i, 'len', len(text))
        print(text[:300].replace('\n', '\\n'))
    browser.close()

from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.connect_over_cdp('http://127.0.0.1:9222')
    page = browser.contexts[0].pages[0]
    print('page', page.url)
    print('div.result-streaming count', page.locator('div.result-streaming').count())
    print('div.stream count', page.locator('div.stream').count())
    print('div.markdown count', page.locator('div.markdown').count())
    print('div[role="textbox"][contenteditable="true"] count', page.locator('div[role="textbox"][contenteditable="true"]').count())
    browser.close()

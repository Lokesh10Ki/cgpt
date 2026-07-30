from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.connect_over_cdp('http://127.0.0.1:9222')
    page = browser.contexts[0].pages[0]
    buttons = page.locator('button')
    print('button count', buttons.count())
    for i in range(min(buttons.count(), 50)):
        b = buttons.nth(i)
        try:
            label = b.get_attribute('aria-label') or b.inner_text()
        except Exception as e:
            label = f'error {e}'
        print(i, repr(label), b.get_attribute('data-testid'))
    browser.close()

import logging
import time
from playwright.sync_api import TimeoutError, sync_playwright

# Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# Configuration
prompt_text = "----------"
chat_url = "https://chatgpt.com/c/69c3e8a5-3c18-8324-8f66-b85cc53732d6"
remote_debug_endpoint = "http://127.0.0.1:9222"
iterations = 80


def find_chat_page(browser):
    for context in browser.contexts:
        for page in context.pages:
            page_url = page.url.rstrip("/")
            if page_url == chat_url.rstrip("/") or page_url.startswith(chat_url.rstrip("/") + "?"):
                logger.info("Found existing ChatGPT tab: %s", page.url)
                return page
    logger.info("No exact ChatGPT tab found. Opening a new tab.")
    context = browser.contexts[0] if browser.contexts else browser.new_context()
    page = context.new_page()
    page.goto(chat_url, timeout=60000)
    return page


def get_prompt_input(page):
    locator = page.locator('div[role="textbox"][contenteditable="true"]')
    if locator.count() and locator.first.is_visible():
        return locator.first
    fallback = page.locator('textarea[name="prompt-textarea"]')
    if fallback.count() and fallback.first.is_visible():
        return fallback.first
    raise RuntimeError("Unable to find ChatGPT prompt input.")


def get_send_button(page):
    button = page.locator('button[aria-label="Send prompt"]')
    if button.count() and button.first.is_visible():
        return button.first
    return None


def wait_for_response(page, old_count: int, old_last_text: str):
    logger.debug("Waiting for response start after prompt send...")
    deadline = time.time() + 60
    started = False
    while time.time() < deadline:
        markdown = page.locator("div.markdown")
        count = markdown.count()
        last_text = markdown.last.inner_text() if count else ""
        if count > old_count:
            logger.debug("Detected new markdown block: %s > %s", count, old_count)
            started = True
            break
        if last_text != old_last_text and last_text.strip():
            logger.debug("Detected change in last markdown text.")
            started = True
            break
        time.sleep(0.5)

    if not started:
        raise TimeoutError("Timed out waiting for response to start.")

    logger.debug("Response generation started; waiting for text to stabilize.")
    stable_deadline = time.time() + 15
    previous_text = last_text
    while time.time() < stable_deadline:
        time.sleep(0.5)
        markdown = page.locator("div.markdown")
        count = markdown.count()
        current_text = markdown.last.inner_text() if count else ""
        if current_text == previous_text:
            logger.debug("Response text stabilized.")
            return
        previous_text = current_text

    logger.debug("Response text did not fully stabilize within 15 seconds; proceeding anyway.")


def get_response_text(page, old_count: int, old_last_text: str) -> str:
    markdown = page.locator("div.markdown")
    count = markdown.count()
    if count > old_count:
        return "\n\n".join(markdown.nth(i).inner_text() for i in range(old_count, count))
    last_text = markdown.last.inner_text()
    return last_text if last_text != old_last_text else ""


def send_next_iteration(page, prompt_text: str, iteration: int) -> str:
    page.wait_for_selector('div[role="textbox"][contenteditable="true"]', timeout=30000)
    prompt_input = get_prompt_input(page)
    old_count = page.locator("div.markdown").count()
    old_last_text = page.locator("div.markdown").last.inner_text() if old_count else ""

    prompt_input.click()
    if prompt_input.evaluate("node => node.tagName.toLowerCase() === 'textarea'"):
        prompt_input.fill("")
        prompt_input.fill(prompt_text)
    else:
        prompt_input.evaluate("node => { node.innerHTML = ''; }")
        prompt_input.type(prompt_text)

    send_button = get_send_button(page)
    if send_button:
        logger.debug("Clicking the Send prompt button.")
        send_button.click()
    else:
        logger.debug("Send prompt button not found; pressing Enter.")
        prompt_input.press("Enter")

    page.wait_for_timeout(200)
    logger.info("Iteration %s sent. Waiting for completion...", iteration)
    wait_for_response(page, old_count, old_last_text)
    response = get_response_text(page, old_count, old_last_text)
    logger.info("Iteration %s response length: %s", iteration, len(response))
    return response


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(remote_debug_endpoint)
        page = find_chat_page(browser)

        for i in range(1, iterations + 1):
            response = send_next_iteration(page, prompt_text, i)
            print(f"--- Iteration {i} response ---")
            print(response)
            print("--------------------------------\n")

        try:
            browser.disconnect()
        except AttributeError:
            browser.close()

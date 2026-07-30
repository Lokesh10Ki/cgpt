# Language: Python
import logging
import os
from playwright.sync_api import TimeoutError, sync_playwright
from docx import Document

# Logging
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s %(levelname)s %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# Configuration
prompt_text = "next iteration"
start_iteration = 21
total_iterations = 80
chat_url = "https://chatgpt.com/c/69c3e8a5-3c18-8324-8f66-b85cc53732d6"
profile_dir = "my_edge_profile"

desktop = os.path.join(os.path.expanduser("~"), "Desktop")
output_docx = os.path.join(desktop, "notes_new.docx")
use_remote_debug = True
remote_debug_endpoint = "http://127.0.0.1:9222"


def get_prompt_input(page):
    logger.debug("Looking for prompt input on the ChatGPT page.")
    locator = page.locator('div[role="textbox"][contenteditable="true"]')
    if locator.count() and locator.first.is_visible():
        logger.debug("Found visible contenteditable textbox input.")
        return locator.first

    fallback = page.locator('textarea[name="prompt-textarea"]')
    if fallback.count() and fallback.first.is_visible():
        logger.debug("Found visible textarea input fallback.")
        return fallback.first

    logger.error("Unable to find a visible ChatGPT prompt input on the page.")
    logger.debug("Contenteditable count=%s visible=%s", locator.count(), [locator.nth(i).is_visible() for i in range(locator.count())])
    logger.debug("Textarea count=%s visible=%s", fallback.count(), [fallback.nth(i).is_visible() for i in range(fallback.count())])
    raise RuntimeError("Unable to find a visible ChatGPT prompt input on the page.")


def wait_for_response_completion(page, old_count: int, old_last_text: str):
    try:
        logger.debug("Waiting for 'Stop generating' indicator to appear.")
        page.wait_for_selector('button:has-text("Stop generating")', timeout=15000)
        logger.debug("Stop generating button appeared. Waiting for it to disappear.")
        page.wait_for_selector('button:has-text("Stop generating")', state="hidden", timeout=60000)
        logger.debug("Stop generating button disappeared. Response should be complete.")
        return
    except TimeoutError:
        logger.debug("No Stop generating button found. Falling back to response text change wait.")

    logger.debug("Waiting for response text to start changing or a new markdown response to appear.")
    page.wait_for_function(
        """
        (oldCount, oldText) => {
            const nodes = Array.from(document.querySelectorAll('div.markdown'));
            if (nodes.length > oldCount) return true;
            if (!nodes.length) return false;
            const lastText = nodes[nodes.length - 1].innerText;
            return lastText !== oldText && lastText.trim().length > 0;
        }
        """,
        arg=[old_count, old_last_text],
        timeout=60000,
    )
    logger.debug("Response started. Waiting briefly for streaming to settle.")
    page.wait_for_timeout(2000)


def get_chatgpt_response(page, prompt_text):
    """Send a prompt to ChatGPT and return the latest response."""
    logger.info("Waiting for ChatGPT prompt input to appear.")
    page.wait_for_selector('div[role="textbox"][contenteditable="true"]', timeout=30000)
    input_locator = get_prompt_input(page)
    old_count = page.locator("div.markdown").count()
    old_last_text = page.locator("div.markdown").last.inner_text() if old_count else ""
    logger.debug("Current markdown count before prompt: %s", old_count)
    logger.debug("Current last markdown text length before prompt: %s", len(old_last_text))

    input_locator.click()
    if input_locator.evaluate("node => node.tagName.toLowerCase() === 'textarea'"):
        logger.debug("Using textarea input to send prompt.")
        input_locator.fill("")
        input_locator.fill(prompt_text)
        input_locator.press("Enter")
    else:
        logger.debug("Using contenteditable div input to send prompt.")
        input_locator.evaluate("node => { node.innerText = ''; }")
        input_locator.type(prompt_text)
        page.keyboard.press("Enter")

    logger.info("Prompt sent, waiting for new response.")
    wait_for_response_completion(page, old_count, old_last_text)
    page.wait_for_timeout(1500)

    response = get_latest_response_text(page, old_count, old_last_text)
    logger.debug("Received response text length: %s", len(response))
    return response


def get_latest_response_text(page, old_count: int, old_last_text: str) -> str:
    markdown_nodes = page.locator("div.markdown")
    count = markdown_nodes.count()
    if count > old_count:
        logger.debug("Collecting response text from new markdown blocks %s through %s", old_count, count - 1)
        parts = [markdown_nodes.nth(index).inner_text() for index in range(old_count, count)]
        return "\n\n".join(parts)

    logger.debug("No new markdown blocks; using last markdown block text change.")
    last_text = markdown_nodes.last.inner_text()
    if last_text != old_last_text:
        return last_text
    return ""


def load_document(path: str) -> Document:
    if os.path.exists(path):
        return Document(path)

    doc = Document()
    doc.add_heading("ChatGPT Responses", level=1)
    return doc


def save_response(doc: Document, prompt_text: str, response_text: str, iteration: int) -> None:
    doc.add_paragraph(f"Iteration {iteration}", style="Heading 2")
    doc.add_paragraph(f"Prompt: {prompt_text}")
    doc.add_paragraph(response_text)
    doc.add_page_break()
    try:
        doc.save(output_docx)
    except PermissionError:
        alt_output = output_docx.replace(".docx", f"_{iteration}.docx")
        logger.warning("Permission denied saving %s, saving to %s instead.", output_docx, alt_output)
        doc.save(alt_output)


def get_browser_and_page(playwright):
    if use_remote_debug:
        logger.info("Connecting to Edge via remote debugging at %s", remote_debug_endpoint)
        browser = playwright.chromium.connect_over_cdp(remote_debug_endpoint)
        logger.debug("Connected to browser. contexts=%s", len(browser.contexts))
        page = None

        for context_index, context in enumerate(browser.contexts):
            logger.debug("Inspecting context %s with %s pages", context_index, len(context.pages))
            for page_index, existing_page in enumerate(context.pages):
                page_url = existing_page.url.rstrip("/")
                desired_url = chat_url.rstrip("/")
                logger.debug("Page %s URL=%s", page_index, page_url)
                if page_url == desired_url or page_url.startswith(desired_url + "?"):
                    page = existing_page
                    logger.info("Matched existing page URL in context %s page %s", context_index, page_index)
                    break
            if page:
                break

        if not page:
            logger.warning("No matching existing ChatGPT tab found. Opening a new tab.")
            context = browser.contexts[0] if browser.contexts else browser.new_context()
            page = context.new_page()
            page.goto(chat_url, timeout=60000)
            logger.info("Opened chat URL in the existing Edge browser instance.")
        else:
            logger.info("Found an existing open ChatGPT tab and attached to it.")

        return browser, page

    browser = playwright.chromium.launch_persistent_context(
        channel="msedge",
        user_data_dir=profile_dir,
        headless=False,
    )
    page = browser.new_page()
    page.goto(chat_url, timeout=60000)
    print(f"Opened ChatGPT chat in Edge using profile '{profile_dir}'.")
    return browser, page


with sync_playwright() as p:
    browser, page = get_browser_and_page(p)
    logger.info("Waiting for page prompt input on the attached page.")
    page.wait_for_selector('div[role="textbox"][contenteditable="true"]', timeout=60000)
    logger.info("Saving responses to: %s", output_docx)

    document = load_document(output_docx)

    for offset in range(total_iterations):
        iteration = start_iteration + offset
        logger.info("Iteration %s/%s - Sending prompt", iteration, start_iteration + total_iterations - 1)

        try:
            response = get_chatgpt_response(page, prompt_text)
            save_response(document, prompt_text, response, iteration)
            logger.info("Saved iteration %s", iteration)
        except Exception as e:
            logger.exception("Error on iteration %s", iteration)
            save_response(document, prompt_text, f"Error: {e}", iteration)

    logger.info("All %s responses saved to %s", total_iterations, output_docx)
    if use_remote_debug:
        try:
            browser.disconnect()
        except AttributeError:
            browser.close()
    else:
        browser.close()

import csv
import time
import os
from playwright.sync_api import sync_playwright

# ============================================================
# CONFIGURATION
# ============================================================
CSV_FILE = "3.csv"
IMAGE_FILE = "1.jpg"
MAX_RETRIES = 2          # How many times to retry a failed group before skipping
WAIT_BETWEEN_POSTS = 15  # Seconds to wait between groups

def count_groups(csv_filepath):
    """Pre-count total valid groups in CSV for progress display."""
    total = 0
    with open(csv_filepath, mode='r', encoding='utf-8') as f:
        for row in csv.reader(f):
            if row and len(row) >= 5 and row[4].strip().startswith("http"):
                total += 1
    return total

def post_to_groups(csv_filepath, image_filepath):
    """Post an image to multiple Facebook groups from a CSV file."""

    image_filepath = os.path.abspath(image_filepath)
    csv_filepath = os.path.abspath(csv_filepath)

    if not os.path.exists(csv_filepath):
        print(f"ERROR: CSV file not found: {csv_filepath}")
        return
    if not os.path.exists(image_filepath):
        print(f"ERROR: Image file not found: {image_filepath}")
        return

    total_groups = count_groups(csv_filepath)
    print(f"Image: {image_filepath}")
    print(f"CSV:   {csv_filepath}")
    print(f"Total groups found: {total_groups}")
    print()

    os.makedirs("debug_screenshots", exist_ok=True)

    # Stats
    succeeded = 0
    failed = 0
    skipped = 0

    with sync_playwright() as p:
        # --- CONNECT TO BROWSER ---
        browser = None
        for attempt in range(5, 0, -1):
            try:
                print(f"Connecting to browser (attempt {6-attempt}/5)...")
                browser = p.chromium.connect_over_cdp("http://localhost:9222")
                print("Connected!\n")
                break
            except Exception:
                if attempt > 1:
                    time.sleep(3)
                else:
                    print("=" * 50)
                    print("FAILED TO CONNECT. Is Chrome running with --remote-debugging-port=9222?")
                    print("=" * 50)
                    return

        if not browser:
            return

        context = browser.contexts[0]
        page = context.new_page()

        # --- READ CSV AND PROCESS GROUPS ---
        with open(csv_filepath, mode='r', encoding='utf-8') as file:
            reader = csv.reader(file)
            current = 0

            for row in reader:
                if not row or len(row) < 5:
                    continue

                group_url = row[4].strip()
                group_name = row[1].strip() if len(row) > 1 else "Unknown"

                if not group_url.startswith("http"):
                    continue

                current += 1
                print(f"{'='*60}")
                print(f"  [{current}/{total_groups}]  {group_name}")
                print(f"  URL: {group_url}")
                print(f"  Stats: ✅ {succeeded} succeeded | ❌ {failed} failed | ⏭ {skipped} skipped")
                print(f"{'='*60}")

                group_success = False

                for retry in range(1, MAX_RETRIES + 1):
                    if retry > 1:
                        print(f"  🔄 Retry {retry}/{MAX_RETRIES}...")

                    try:
                        # STEP 0: Navigate
                        print(f"  Navigating...")
                        try:
                            page.goto(group_url, wait_until="load", timeout=45000)
                            page.wait_for_timeout(5000)
                        except Exception as e:
                            print(f"  Navigation issue: {e}")

                        # STEP 1: Click "Write something..."
                        print(f"  Step 1: Opening post dialog...")
                        write_btn = None
                        for text in ["Write something...", "Create a public post...", "কিছু লিখুন..."]:
                            try:
                                el = page.get_by_text(text, exact=False).first
                                if el.is_visible(timeout=3000):
                                    write_btn = el
                                    print(f"    Found: '{text}'")
                                    break
                            except:
                                continue

                        if write_btn:
                            write_btn.click()
                        else:
                            raise Exception("Could not find 'Write something...' button")

                        time.sleep(4)

                        # STEP 2: Upload image (inside dialog only)
                        print(f"  Step 2: Uploading image...")
                        dialog_file_input = page.locator("div[role='dialog'] input[type='file']").first

                        if dialog_file_input.count() > 0:
                            dialog_file_input.set_input_files(image_filepath)
                            print(f"    Image sent!")
                        else:
                            alt_input = page.locator("input[type='file'][accept^='image']").first
                            if alt_input.count() > 0:
                                alt_input.set_input_files(image_filepath)
                                print(f"    Image sent (alt input)!")
                            else:
                                raise Exception("No file input found in dialog")

                        print("    Waiting for image to process (10s)...")
                        time.sleep(10)

                        # STEP 3: Click Post button
                        print(f"  Step 3: Posting...")
                        post_btn = page.locator("div[role='dialog'] div[aria-label='Post'][role='button']").first
                        if not post_btn.is_visible():
                            post_btn = page.locator("div[role='dialog']").get_by_role("button", name="Post").first

                        # Wait for button to become enabled
                        for wait_sec in range(15):
                            disabled = post_btn.get_attribute("aria-disabled")
                            if disabled != "true":
                                break
                            print(f"    Post button disabled, waiting... ({wait_sec+1}s)")
                            time.sleep(1)

                        disabled = post_btn.get_attribute("aria-disabled")
                        if disabled == "true":
                            raise Exception("Post button never became enabled (image may not have uploaded)")

                        post_btn.click()
                        print(f"    ✅ POST CLICKED!")
                        time.sleep(8)

                        group_success = True
                        succeeded += 1
                        break  # Success, no more retries needed

                    except Exception as e:
                        print(f"    ❌ Attempt {retry} failed: {e}")
                        # Try to close any open dialog before retrying
                        try:
                            close_btn = page.locator("div[role='dialog'] div[aria-label='Close']").first
                            if close_btn.is_visible():
                                close_btn.click()
                                time.sleep(1)
                        except:
                            pass
                        page.screenshot(path=f"debug_screenshots/error_{current}_attempt{retry}.png")

                if not group_success:
                    failed += 1
                    print(f"  ⏭ Skipping group after {MAX_RETRIES} failed attempts.")

                remaining = total_groups - current
                print(f"\n  📊 Progress: {current}/{total_groups} done | {remaining} remaining")
                print(f"  📊 Results:  ✅ {succeeded} | ❌ {failed}")

                if current < total_groups:
                    print(f"  ⏳ Waiting {WAIT_BETWEEN_POSTS}s before next group...\n")
                    time.sleep(WAIT_BETWEEN_POSTS)

        # --- FINAL SUMMARY ---
        print(f"\n{'='*60}")
        print(f"  🏁 ALL DONE!")
        print(f"  Total groups: {total_groups}")
        print(f"  ✅ Succeeded:  {succeeded}")
        print(f"  ❌ Failed:     {failed}")
        print(f"  Success rate: {(succeeded/total_groups*100) if total_groups > 0 else 0:.1f}%")
        print(f"{'='*60}")
        page.close()


if __name__ == "__main__":
    post_to_groups(CSV_FILE, IMAGE_FILE)

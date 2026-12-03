"""
Run this LOCALLY on your own computer (not on the server). It opens a real, visible
browser: YOU type the FedEx username/password and the SMS code yourself -- this script never
sees or stores them. When you're signed in it saves ONLY the Okta (purpleid.okta.com) cookies
to ./okta_trust.json. Copy that file to the server's /root/fedex/ folder: the monitor then
presents "this device is already verified" to Okta, which can skip the SMS code step.

Usage
    pip3 install playwright
    python3 -m playwright install chromium
    python3 fedex_trust_login.py
Then:
    scp okta_trust.json root@<server-ip>:/root/fedex/
"""
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
OUT = HERE / "okta_trust.json"
HOMEPAGE_URL = "https://mybizaccount.fedex.com/"

print("A browser window will open. Sign in to FedEx yourself (username, password, SMS code).\n"
      "If you see a 'remember this device' / 'Do not challenge me on this device' option, tick it.\n"
      "Once you are signed in and see your FedEx account page, come back here and press Enter.")

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False, channel="chromium")
    ctx = browser.new_context(viewport={"width": 1366, "height": 768})
    page = ctx.new_page()
    page.goto(HOMEPAGE_URL)
    input("\nPress Enter once you're signed in... ")
    st = ctx.storage_state()
    browser.close()

keep = {
    "cookies": [c for c in st.get("cookies", []) if "okta.com" in c.get("domain", "")],
    "origins": [o for o in st.get("origins", []) if "okta.com" in o.get("origin", "")],
}
if not keep["cookies"]:
    raise SystemExit("No Okta cookies were found -- were you signed in? Nothing saved.")
OUT.write_text(json.dumps(keep))
print(f"Saved {len(keep['cookies'])} Okta cookies to {OUT}.")
print("Now copy it to the server:  scp okta_trust.json root@<server-ip>:/root/fedex/")

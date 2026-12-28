"""Check, or with --write update, the script fingerprint in index.html.

The page's security policy only runs the script whose fingerprint it lists.
Run this with --write after any edit to the script, or the page will not start.
"""
import base64
import hashlib
import pathlib
import re
import sys

page = pathlib.Path(__file__).resolve().parent.parent / "index.html"
html = page.read_text(encoding="utf-8")
script = re.search(r"<script>(.*?)</script>", html, re.S).group(1)
right = "sha256-" + base64.b64encode(hashlib.sha256(script.encode("utf-8")).digest()).decode()
if f"'{right}'" in html:
    print("Script fingerprint is right.")
elif "--write" in sys.argv:
    page.write_text(re.sub(r"'sha256-[^']*'", lambda _: f"'{right}'", html, count=1), encoding="utf-8")
    print("Script fingerprint updated.")
else:
    sys.exit("Script fingerprint is out of date. Run: python3 tests/csp_hash.py --write")

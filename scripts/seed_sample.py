"""One-off: save the NAFDAC alert list and a sample of alert pages as test fixtures."""
import re, time, urllib.request
from pathlib import Path

OUT = Path("tests/fixtures"); OUT.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "drug-alert-checker/1.0 (+https://github.com/ayoadeiyiade/drug-alert-checker)"}
LIST = "https://nafdac.gov.ng/category/recalls-and-alerts/"

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return r.read()

html = get(LIST); (OUT / "list.html").write_bytes(html)
text = html.decode("utf-8", "ignore")
links = list(dict.fromkeys(re.findall(r'href="(https://nafdac\.gov\.ng/[^"#?]+/)"', text)))
alerts = [l for l in links if re.search(r"alert|recall|counterfeit|falsified|blacklist|clarification", l)]
print(len(html), "bytes,", len(links), "links,", len(alerts), "alert-like links")
picks = alerts[:15] + alerts[15::25]
for i, url in enumerate(picks):
    try:
        (OUT / f"alert_{i:02d}.html").write_bytes(get(url))
        (OUT / f"alert_{i:02d}.url").write_text(url)
        print("ok", url)
    except Exception as e:
        print("FAIL", url, e)
    time.sleep(1)

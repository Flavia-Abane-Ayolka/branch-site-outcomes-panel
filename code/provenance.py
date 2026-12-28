"""Plain summary: records where every downloaded file came from. You do not need to open this file."""
import datetime, hashlib, os
LOG = os.path.join(os.path.dirname(__file__), "..", "data", "raw", "PROVENANCE.txt")

def record(path, url, note=""):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    name = os.path.basename(path)
    line = " | ".join(x for x in (datetime.date.today().isoformat(), name,
        f"{os.path.getsize(path)} bytes", f"sha256:{h.hexdigest()}", url, note) if x)
    old = []
    if os.path.exists(LOG):
        old = [l for l in open(LOG, encoding="utf-8").read().splitlines() if l and f" | {name} | " not in l]
    with open(LOG, "w", encoding="utf-8") as f:
        f.write("\n".join(sorted(old + [line], key=lambda l: l.split(" | ")[1])) + "\n")

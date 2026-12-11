"""Collect @@DATA blocks from saved browser tool outputs into raw/ files."""
import glob, json, re, os, sys
OUT = "/home/claude/fertility_kr_jp/raw"
pat = re.compile(r"@@DATA (\S+)[^\n]*\n(.*?)\n@@END", re.S)
saved = []
for fp in sorted(glob.glob("/tmp/claude-tool-results/*/*javascript_tool*.txt")):
    try:
        arr = json.load(open(fp, encoding="utf-8"))
    except Exception:
        continue
    for part in arr:
        t = part.get("text", "")
        # strip trailing context lines appended by tool, then decode JSON string
        m = re.match(r'^(".*")', t, re.S)
        s = t
        if t.startswith('"'):
            end = t.rfind('"')
            try:
                s = json.loads(t[: end + 1])
            except Exception:
                s = t
        if "@@DATA" in s and "@@END" not in s:
            continue
        for name, body in pat.findall(s):
            path = os.path.join(OUT, name + ".csv")
            with open(path, "w", encoding="utf-8") as f:
                f.write(body)
            saved.append((name, len(body)))
for n, l in saved:
    print(n, l)

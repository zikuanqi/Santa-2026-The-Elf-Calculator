import os
ROOT = os.environ.get("SANTA_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import json, os, re, sys, html, glob

OUT = os.path.join(ROOT, 'topics')


def strip_html(s):
    s = s or ""
    s = re.sub(r"<br\s*/?>", "\n", s)
    s = re.sub(r"</p>", "\n", s)
    s = re.sub(r"<li>", "\n- ", s)
    s = re.sub(r"<code>", "`", s)
    s = re.sub(r"</code>", "`", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


topics = json.load(open(os.path.join(OUT, "topics.json"), encoding="utf-8"))
by_id = {}
for t in topics:
    by_id.setdefault(str(t.get("id")), t)

want = sys.argv[1:] if len(sys.argv) > 1 else None
if not want:
    # topics we have messages for, in our preferred order
    want = ["759756", "767579", "767911", "767475", "765772", "766739",
            "768168", "767343", "768261", "767944", "766888", "765054"]

for tid in want:
    t = by_id.get(tid, {})
    print("\n" + "=" * 100)
    print("TOPIC", tid, "|", t.get("title"))
    print("=" * 100)
    fn = os.path.join(OUT, f"{tid}.json")
    if not os.path.exists(fn):
        print("(no messages saved)")
        continue
    j = json.load(open(fn, encoding="utf-8"))
    for i, m in enumerate(j.get("messages", [])):
        c = m.get("contentNullable") or m.get("content") or ""
        print(f"\n--- message {i} (author {m.get('authorNameNullable') or m.get('authorName')}), votes {m.get('votes')} ---")
        print(strip_html(c))

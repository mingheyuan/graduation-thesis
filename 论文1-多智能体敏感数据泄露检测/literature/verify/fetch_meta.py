"""抓取期刊官网文章页的 citation_* / DC.* 元数据，用于核实中文文献。
用法: python fetch_meta.py urls.txt out.jsonl
"""
import json, re, ssl, sys, urllib.request

ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"}

def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=40, context=ctx) as r:
        raw = r.read()
        final = r.geturl()
    for enc in ("utf-8", "gb18030"):
        try:
            return final, raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return final, raw.decode("utf-8", "replace")

def metas(html):
    out = {}
    for m in re.finditer(r'<meta\s+[^>]*?(?:name|property)\s*=\s*["\']([^"\']+)["\'][^>]*?content\s*=\s*["\']([^"\']*)["\']', html, re.I):
        k, v = m.group(1), m.group(2).strip()
        if re.match(r'(citation_|dc\.|DC\.|prism\.)', k) and v:
            out.setdefault(k, []).append(v)
    for m in re.finditer(r'<meta\s+[^>]*?content\s*=\s*["\']([^"\']*)["\'][^>]*?(?:name|property)\s*=\s*["\']([^"\']+)["\']', html, re.I):
        k, v = m.group(2), m.group(1).strip()
        if re.match(r'(citation_|dc\.|DC\.|prism\.)', k) and v:
            out.setdefault(k, []).append(v)
    t = re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
    out["_title"] = t.group(1).strip()[:200] if t else None
    return out

if __name__ == "__main__":
    with open(sys.argv[2], "a", encoding="utf-8") as f:
        for u in [l.strip() for l in open(sys.argv[1]) if l.strip() and not l.startswith("#")]:
            try:
                final, html = fetch(u)
                m = metas(html)
                rec = {"url": u, "final": final, "meta": m, "len": len(html)}
            except Exception as e:
                rec = {"url": u, "error": str(e)}
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            keep = ("citation_title", "citation_author", "citation_authors", "citation_journal_title", "citation_date", "citation_publication_date", "citation_year", "citation_volume", "citation_issue", "citation_firstpage", "citation_lastpage", "citation_doi", "_title")
            print("##", u); print("  ", {k: v for k, v in rec.get("meta", {}).items() if k in keep} or rec.get("error"))

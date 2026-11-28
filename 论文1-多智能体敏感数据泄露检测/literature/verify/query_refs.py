"""逐篇核实候选文献：按标题查询 DBLP 与 arXiv 公开接口，保存原始返回摘要。
用法: python query_refs.py candidates.txt out.jsonl
"""
import json, sys, time, urllib.parse, urllib.request, xml.etree.ElementTree as ET

UA = {"User-Agent": "ref-checker/0.1"}

def get(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")

def dblp(title):
    url = "https://dblp.org/search/publ/api?format=json&h=5&q=" + urllib.parse.quote(title)
    try:
        js = json.loads(get(url))
    except Exception as e:
        return [{"error": str(e)}]
    out = []
    for h in js.get("result", {}).get("hits", {}).get("hit", []) or []:
        i = h["info"]
        au = i.get("authors", {}).get("author", [])
        if isinstance(au, dict):
            au = [au]
        out.append({"title": i.get("title"), "authors": [a.get("text") for a in au],
                    "venue": i.get("venue"), "year": i.get("year"), "type": i.get("type"),
                    "doi": i.get("doi"), "pages": i.get("pages"), "volume": i.get("volume"),
                    "number": i.get("number"), "ee": i.get("ee")})
    return out

def arxiv(title):
    q = 'ti:"%s"' % title.replace('"', "")
    url = "http://export.arxiv.org/api/query?max_results=3&search_query=" + urllib.parse.quote(q)
    try:
        root = ET.fromstring(get(url))
    except Exception as e:
        return [{"error": str(e)}]
    ns = {"a": "http://www.w3.org/2005/Atom"}
    out = []
    for e in root.findall("a:entry", ns):
        out.append({"id": e.findtext("a:id", namespaces=ns),
                    "title": " ".join(e.findtext("a:title", namespaces=ns).split()),
                    "authors": [x.findtext("a:name", namespaces=ns) for x in e.findall("a:author", ns)],
                    "published": e.findtext("a:published", namespaces=ns)})
    return out

if __name__ == "__main__":
    titles = [l.strip() for l in open(sys.argv[1], encoding="utf-8") if l.strip() and not l.startswith("#")]
    with open(sys.argv[2], "a", encoding="utf-8") as f:
        for t in titles:
            rec = {"query": t, "dblp": dblp(t)}
            time.sleep(1.5)
            rec["arxiv"] = arxiv(t)
            time.sleep(3)
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            print("OK", t, "| dblp:", len(rec["dblp"]), "| arxiv:", len(rec["arxiv"]), flush=True)

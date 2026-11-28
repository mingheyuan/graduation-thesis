"""对已在 arXiv 确认存在的文献，查询 Semantic Scholar 与 Crossref 获取正式发表出处。
用法: python query_venue.py raw_en.jsonl venue_en.jsonl
"""
import json, sys, time, urllib.parse, urllib.request

UA = {"User-Agent": "ref-checker/0.1"}

def get(url, tries=6):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception as e:
            err = str(e)
            time.sleep(4 * (k + 1))
    return {"error": err}

def s2_arxiv(aid):
    f = "title,venue,year,publicationVenue,externalIds,journal,publicationDate,authors"
    return get("https://api.semanticscholar.org/graph/v1/paper/arXiv:%s?fields=%s" % (aid, f))

def crossref(title):
    url = "https://api.crossref.org/works?rows=3&select=title,author,issued,container-title,DOI,volume,issue,page,type,publisher&query.bibliographic=" + urllib.parse.quote(title)
    js = get(url)
    out = []
    for it in js.get("message", {}).get("items", []):
        out.append({"title": (it.get("title") or [""])[0], "container": (it.get("container-title") or [""])[0],
                    "year": (it.get("issued", {}).get("date-parts") or [[None]])[0][0], "doi": it.get("DOI"),
                    "volume": it.get("volume"), "issue": it.get("issue"), "page": it.get("page"), "type": it.get("type"),
                    "publisher": it.get("publisher"),
                    "authors": ["%s %s" % (a.get("given", ""), a.get("family", "")) for a in it.get("author", [])][:6]})
    return out

if __name__ == "__main__":
    done = set()
    try:
        done = {json.loads(l)["query"] for l in open(sys.argv[2], encoding="utf-8")}
    except FileNotFoundError:
        pass
    with open(sys.argv[2], "a", encoding="utf-8") as f:
        for l in open(sys.argv[1], encoding="utf-8"):
            r = json.loads(l)
            if r["query"] in done:
                continue
            rec = {"query": r["query"]}
            ax = [a for a in r.get("arxiv", []) if "id" in a and a["title"].lower()[:25] == r["query"].lower()[:25]]
            if ax:
                aid = ax[0]["id"].split("/")[-1].split("v")[0]
                rec["arxiv_id"] = aid
                s = s2_arxiv(aid)
                rec["s2"] = {k: s.get(k) for k in ("title", "venue", "year", "journal", "publicationDate", "externalIds", "error")}
                if s.get("publicationVenue"):
                    rec["s2"]["pubvenue"] = s["publicationVenue"].get("name")
                rec["s2"]["n_authors"] = len(s.get("authors") or [])
                rec["s2"]["authors"] = [a["name"] for a in (s.get("authors") or [])][:8]
                time.sleep(3)
            rec["crossref"] = crossref(r["query"])
            f.write(json.dumps(rec, ensure_ascii=False) + "\n"); f.flush()
            s2 = rec.get("s2", {})
            print("##", r["query"][:60], "\n   S2:", s2.get("venue"), "|", s2.get("pubvenue"), "|", s2.get("year"), "|", s2.get("journal"), "|", (s2.get("externalIds") or {}).get("DOI"), s2.get("error"))
            for c in rec["crossref"][:2]:
                print("   CR:", c["title"][:60], "|", c["container"], c["year"], c["volume"], c["issue"], c["page"], c["doi"], c["type"])
            sys.stdout.flush()
            time.sleep(1)

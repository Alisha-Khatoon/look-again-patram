"""The whole experiment. Every model answer is saved at once, so a stopped run carries on where it was."""
import json, os, threading, time, hashlib, io, sys, collections as C
import core
OUT = os.environ.get("OUT", "/kaggle/working/results"); os.makedirs(OUT, exist_ok=True)
DOCS = {"itc2005": "DUDE_073c5e237cfc190effc8ff2a3b0f7fe5", "itc2007": "DUDE_f86d073b0d735ac873a65d906ba82758", "itc2010": "DUDE_17bf090664516bca69bc6e6ddc0835ca"}
SAME = " Keep the reading order. Copy every table in full. For every chart, write its data as a table. Do not add anything that is not on the page."
READ = {"markdown": "Parse this document to Markdown." + SAME, "json": "Parse this document to JSON." + SAME,
        "html": "Parse this document page to HTML code. Use plain tags only, with no CSS and no style." + SAME, "card": core.CARD}
LIMIT = {"markdown": 2600, "json": 3200, "html": 3200, "card": 220}
FORMAT_DOCS = ("itc2005", "itc2010")      # json and html are read for these two reports only, to save GPU time
QS = json.load(open("questions.json", encoding="utf-8"))
lock = threading.RLock()

class Store:
    def __init__(s, name): s.f = f"{OUT}/{name}.json"; s.d = json.load(open(s.f, encoding="utf-8")) if os.path.exists(s.f) else {}
    def put(s, k, v):
        with lock:
            s.d[k] = v; t = s.f + ".tmp"; json.dump(s.d, open(t, "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(t, s.f)
reads, answers, final = Store("reads"), Store("answers"), Store("final")

def pool(jobs, work, n, title, stop=None):
    """n workers, one for each GPU. work(gpu, job)."""
    jobs = list(jobs); total = len(jobs); t0 = time.time(); done = [0]
    if not total: return
    print(f"\n{title}: {total} to do", flush=True)
    def go(g):
        while True:
            with lock:
                if not jobs or (stop and time.time() > stop): return
                j = jobs.pop(0)
            work(g, j)
            with lock:
                done[0] += 1; el = time.time() - t0
                if done[0] % 4 == 0 or done[0] == total: print(f"  {done[0]}/{total}  {el/60:.0f} min gone, about {el/done[0]*(total-done[0])/60:.0f} min left", flush=True)
    T = [threading.Thread(target=go, args=(i,)) for i in range(n)]; [t.start() for t in T]; [t.join() for t in T]
    if done[0] < total: print(f"  stopped by the clock with {total-done[0]} left")

def safe(fn, *a):
    for i in range(2):
        try: return fn(*a)
        except Exception as e:
            err = repr(e)[:300]; print("  retry after", err[:140], flush=True)
            try:
                import torch, gc; gc.collect(); torch.cuda.empty_cache()
            except Exception: pass
    return dict(text="", seconds=0, tokens=0, error=err)

def read_pages(images, look, n, fmts, docs, stop=None):
    jobs = [(f, p) for d in docs for p in images if p.startswith(d + "/") for f in fmts if not reads.d.get(f"{f}|{p}", {}).get("text")]
    pool(jobs, lambda g, j: reads.put(f"{j[0]}|{j[1]}", safe(look, g, images[j[1]], READ[j[0]], LIMIT[j[0]])), n, "Reading pages as " + ", ".join(fmts), stop)

def texts(fmt, docs): return {k.split("|")[1]: v["text"] for k, v in reads.d.items() if k.startswith(fmt + "|") and k.split("|")[1].split("/")[0] in docs}
def ready(fmt, docs, images): return all(f"{fmt}|{p}" in reads.d for p in images if p.split("/")[0] in docs)
def natural(d): return dict(sorted(d.items(), key=lambda x: (x[0].split("/")[0], int(x[0].split("/")[1]))))

def ask_model(fn, g, image, prompt, key):
    k = hashlib.sha1((key + prompt).encode()).hexdigest()
    if not answers.d.get(k, {}).get("text"): answers.put(k, safe(fn, g, image, prompt, 90) if image is not None else safe(fn, g, prompt, 90))
    return answers.d[k]

def system(name, fmt, docs, images, look, write, embed, n, years=None, by_image=False, stop=None):
    """by_image False: Patram answers from the text of the top 3 pages. True: it looks at the top 3 page images, one at a time, until one holds the answer."""
    pages = natural(texts(fmt, docs)); ix = core.Index(pages, years, embed)
    qs = [q for q in QS if q["set"] == "not_in_reports" or q["page"].split("/")[0] in docs]
    if len(docs) < 3: qs = [q for q in qs if q["set"] == "benchmark"]
    def one(g, q):
        k = f"{name}|{q['id']}"
        if k in final.d and not final.d[k].get("error"): return
        order = ix.search(q["question"]); top = order[:3]; raw, sec, err = [], 0, None
        if by_image:
            ans, cite = "NOT FOUND", None
            for p in top:
                y = (years or {}).get(p.split("/")[0]); lab = f"This page is from the company's report for the financial year ended 31st March {y}. " if y else ""
                r = ask_model(look, g, images[p], core.LOOK_Q.format(label=lab, q=q["question"]), p); raw.append(r["text"]); sec += r["seconds"]; err = err or r.get("error")
                a = core.parse(r["text"])[0]
                if not core.not_found(a): ans, cite = a, p; break
        else:
            body = "\n\n".join(f"[Page {l}]\n{pages[p][:9000]}" for l, p in zip("ABC", top))
            r = ask_model(write, g, None, core.TEXT_Q.format(pages=body, q=q["question"]), "text"); raw.append(r["text"]); sec += r["seconds"]; err = r.get("error")
            ans, l = core.parse(r["text"]); cite = top["ABC".index(l)] if l and "ABC".index(l) < len(top) else None
        final.put(k, dict(system=name, id=q["id"], set=q["set"], type=q["type"], question=q["question"], gold=q["answer"], gold_page=q["page"], top=order[:10], rank=order.index(q["page"]) + 1 if q["page"] in order else None,
                          answer=ans, cited=cite, auto=core.not_found(ans) if q["set"] == "not_in_reports" else core.correct(ans, q["answer"], q["form"]), seconds=round(sec, 1), raw=raw, **({"error": err} if err else {})))
    pool([q for q in qs if f"{name}|{q['id']}" not in final.d or final.d[f"{name}|{q['id']}"].get("error")], one, n, f"Answering: {name}", stop)

def summary():
    print("\n===== RESULT (copy from here) =====")
    S = C.defaultdict(list)
    for r in final.d.values(): S[(r["system"], r["set"])].append(r)
    print(f"{'system':<34}{'questions':<16}{'n':>4}{'page 1st':>10}{'in top 3':>10}{'right*':>8}{'cited ok':>10}{'sec':>7}")
    for (s, st), v in S.items():
        n = len(v); pc = lambda f: f"{100*sum(map(bool, map(f, v)))/n:.0f}%"; none = st == "not_in_reports"
        print(f"{s:<34}{st:<16}{n:>4}{'-' if none else pc(lambda r: r['rank'] == 1):>10}{'-' if none else pc(lambda r: r['rank'] and r['rank'] <= 3):>10}{pc(lambda r: r['auto']):>8}{'-' if none else pc(lambda r: r['cited'] == r['gold_page']):>10}{sum(r['seconds'] for r in v)/n:>7.1f}")
    print("* strict automatic check, before a person looks at the answers. For not_in_reports, right means it said NOT FOUND.")
    for f in READ:
        v = [x for k, x in reads.d.items() if k.startswith(f + "|")]
        if v: print(f"{f}: {len(v)} pages, {sum(x['seconds'] for x in v)/len(v):.0f} s and {sum(x['tokens'] for x in v)/len(v):.0f} tokens a page, {sum(x['tokens'] >= LIMIT[f] for x in v)} cut off, {sum('error' in x for x in v)} errors")
    print("Errors while answering:", sum("error" in r for r in final.d.values())); print("===== END =====")

def tesseract(images):
    import pytesseract
    for p, im in images.items():
        if f"tesseract|{p}" not in reads.d:
            t = time.time(); x = pytesseract.image_to_string(im); reads.put(f"tesseract|{p}", dict(text=x, seconds=round(time.time() - t, 1), tokens=0))

def everything(images, look, write, embed, n, stop_reading=None, stop_all=None):
    A = tuple(DOCS); base = dict(images=images, look=look, write=write, embed=embed, n=n, stop=stop_all)
    ocr = threading.Thread(target=tesseract, args=(images,)); ocr.start()
    read_pages(images, look, n, ("card", "markdown"), A); ocr.join()
    years, votes = core.report_years(texts("card", A)); print("Report years found by Patram:", years, votes); json.dump(dict(years=years, votes=votes), open(OUT + "/years.json", "w"))
    system("1 Tesseract, text", "tesseract", A, **base)
    system("2 Patram Markdown, text", "markdown", A, **base)
    system("3 Ours: year + look again", "markdown", A, years=years, by_image=True, **base)
    summary()
    for f in ("json", "html"):
        read_pages(images, look, n, (f,), FORMAT_DOCS, stop_reading)
    for f in ("tesseract", "markdown", "json", "html"):
        if ready(f, FORMAT_DOCS, images): system(f"2 reports, {f}, text", f, FORMAT_DOCS, **base)
        else: print(f"{f}: not every page was read in time, so it is not scored")
    system("4 Markdown + year, text", "markdown", A, years=years, **base)
    summary()

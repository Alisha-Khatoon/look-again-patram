"""Follow-up run, planned after the main results were known. It reuses the saved page text and the same search."""
import ast, hashlib, operator, re
import core, run
YEAR = "This page is from the company's report for the financial year ended 31st March {y}. "
CALC_Q = ("{label}Answer the question using only this page.\nQuestion: {q}\n\nReply in exactly three lines:\n"
          "Numbers: <copy every number you need from the page, each with its row and column name>\n"
          "Calculation: <if the question needs a sum, difference, count or percentage, write only the arithmetic, like 250 - 100. Otherwise write NONE>\n"
          "Answer: <a short answer, in English>\n"
          "If this page does not contain the answer, or it is about a different company or year than the question, write Answer: NOT FOUND. Do not guess.")
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
def calculate(line):
    """Works out plain arithmetic only. Anything else gives None, and then Patram's own answer stands."""
    s = re.sub(r"(?<=\d),(?=\d)", "", line.split("=")[0]).replace("\u00d7", "*").replace("\u2212", "-").replace("%", "").strip()
    if not re.fullmatch(r"[\d.\s+\-*/()]+", s) or not re.search(r"\d\)*\s+[-+*/]\s+\(*\d", s): return None
    def go(n):
        if isinstance(n, ast.Constant): return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in OPS: return OPS[type(n.op)](go(n.left), go(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub): return -go(n.operand)
        raise ValueError
    try: return f"{go(ast.parse(s, mode='eval').body):.2f}".rstrip("0").rstrip(".")
    except Exception: return None

def follow(name, images, look, write, embed, n, years, mode):
    """mode text: exactly our prompt and page order, but with the page's text in place of its image. mode calc: the image, with arithmetic done by code."""
    pages = run.natural(run.texts("markdown", tuple(run.DOCS))); ix = core.Index(pages, years, embed)
    def one(g, q):
        order = ix.search(q["question"]); raw, sec, err, ans, cite = [], 0, None, "NOT FOUND", None
        for p in order[:3]:
            lab = YEAR.format(y=years[p.split("/")[0]])
            prompt = (CALC_Q if mode == "calc" else core.LOOK_Q).format(label=lab, q=q["question"])
            if mode == "text": prompt = f"[Page]\n{pages[p]}\n\n" + prompt
            k = hashlib.sha1((name + p + prompt).encode()).hexdigest()
            if not run.answers.d.get(k, {}).get("text"):
                run.answers.put(k, run.safe(write, g, prompt, 90) if mode == "text" else run.safe(look, g, images[p], prompt, 260))
            r = run.answers.d[k]; raw.append(r["text"]); sec += r["seconds"]; err = err or r.get("error"); a = core.parse(r["text"])[0]
            if core.not_found(a): continue
            m = re.search(r"Calculation\s*:\s*(.+)", r["text"], re.I) if mode == "calc" else None; c = calculate(m.group(1)) if m else None
            ans, cite = c or a, p; break
        run.final.put(f"{name}|{q['id']}", dict(system=name, id=q["id"], set=q["set"], type=q["type"], question=q["question"], gold=q["answer"], gold_page=q["page"], top=order[:10],
            rank=order.index(q["page"]) + 1 if q["page"] else None, answer=ans, cited=cite, auto=core.not_found(ans) if q["set"] == "not_in_reports" else core.correct(ans, q["answer"], q["form"]), seconds=round(sec, 1), raw=raw, **({"error": err} if err else {})))
    run.pool([q for q in run.QS if f"{name}|{q['id']}" not in run.final.d or run.final.d[f"{name}|{q['id']}"].get("error")], one, n, "Answering: " + name)
def go(images, look, write, embed, n=2):
    years = run.json.load(open(run.OUT + "/years.json"))["years"]
    follow("5 Text, one page at a time", images, look, write, embed, n, years, "text"); run.summary()
    follow("6 Ours + code does the sums", images, look, write, embed, n, years, "calc"); run.summary()

"""One command that prints every result: python evaluate.py
It scores the saved answers in results/ again, so it needs no GPU. Run track2_background.ipynb to search, read and answer again from the start."""
import json, random, sys, collections as C, os
import core
R = sys.argv[1] if len(sys.argv) > 1 else "results"
Q = {q["id"]: q for q in json.load(open("questions.json", encoding="utf-8"))}
F = json.load(open(R + "/final.json", encoding="utf-8"))
# manual.json holds answers whose automatic mark was changed on review, with a reason for each: {"system|id": {"right": true, "why": "..."}}
M = json.load(open(R + "/manual.json", encoding="utf-8")) if os.path.exists(R + "/manual.json") else {}
def auto(r):
    q = Q[r["id"]]; return core.not_found(r["answer"]) if q["set"] == "not_in_reports" else core.correct(r["answer"], q["answer"], q["form"])
def right(k, r): return M[k]["right"] if k in M else auto(r)
def interval(v, n=4000):
    rnd = random.Random(7); s = sorted(sum(rnd.choices(v, k=len(v))) / len(v) for _ in range(n)); return s[int(.025 * n)], s[int(.975 * n)]
G = C.defaultdict(list)
for k, r in F.items(): G[(r["system"], r["set"])].append((k, r))
p = lambda v: f"{100*sum(v)/len(v):.0f}%" if v else "-"
print(f"{'system':<32}{'questions':<16}{'n':>4}{'page 1st':>10}{'top 3':>8}{'right':>8}{'95% range':>13}{'wrong':>8}{'not found':>11}{'cited ok':>10}")
for (s, st), v in G.items():
    ok = [bool(right(k, r)) for k, r in v]; nf = [core.not_found(r["answer"]) for _, r in v]; none = st == "not_in_reports"; lo, hi = interval(ok)
    wrong = [not a and not (b and not none) for a, b in zip(ok, nf)]
    print(f"{s:<32}{st:<16}{len(v):>4}{'-' if none else p([r['rank']==1 for _,r in v]):>10}{'-' if none else p([bool(r['rank']) and r['rank']<=3 for _,r in v]):>8}{p(ok):>8}{f'{100*lo:.0f}-{100*hi:.0f}%':>13}{p(wrong):>8}{p(nf):>11}{'-' if none else p([r['cited']==r['gold_page'] for _,r in v]):>10}")
print("\nright: automatic check" + (f", with {len(M)} marks changed on review, each with a reason in manual.json" if M else "") + ". wrong: gave a wrong answer instead of saying NOT FOUND.")
print("\nBy type of evidence (benchmark questions, right answers)")
T = C.defaultdict(list)
for k, r in F.items():
    if r["set"] == "benchmark": T[(r["system"], r["type"])].append(bool(right(k, r)))
for (s, t), v in T.items(): print(f"  {s:<32}{t:<8}{sum(v):>3}/{len(v)}")
print("\nTop page from the wrong year's report (questions that name a year)")
W = C.defaultdict(list)
for r in F.values():
    if r["gold_page"] and core.question_year(r["question"]): W[r["system"]].append(r["top"][0].split("/")[0] != r["gold_page"].split("/")[0])
for s, v in W.items(): print(f"  {s:<32}{sum(v)}/{len(v)}")
D = json.load(open(R + "/reads.json", encoding="utf-8")); S = C.defaultdict(list)
for k, x in D.items(): S[k.split("|")[0]].append(x)
print("\nReading cost (4-bit, one T4 for each page)")
for f, v in S.items(): print(f"  {f:<10}{len(v):>3} pages  {sum(x['seconds'] for x in v)/len(v):>6.1f} s  {sum(x['tokens'] for x in v)/len(v):>6.0f} tokens a page")
from math import comb
print("\nSame benchmark questions, ours against each system (exact sign test)")
B = [i for i, q in Q.items() if q["set"] == "benchmark"]; ours = "3 Ours: year + look again"; ok = lambda s, i: bool(right(f"{s}|{i}", F[f"{s}|{i}"]))
for s in sorted({r["system"] for r in F.values()} - {ours}):
    w = sum(ok(ours, i) and not ok(s, i) for i in B); l = sum(ok(s, i) and not ok(ours, i) for i in B); n = w + l
    print(f"  {s:<32}only ours right {w}, only the other right {l}, p = {min(1, 2 * sum(comb(n, k) for k in range(max(w, l), n + 1)) / 2 ** n):.4f}")
bad = [i for i in B if not ok(ours, i)]; print(f"\nOurs: {len(bad)} wrong, {sum(F[f'{ours}|{i}']['cited'] == Q[i]['page'] for i in bad)} of them on the correct page")
print("Automatic check alone, benchmark:", ", ".join(f"{s} {100 * sum(bool(auto(F[f'{s}|{i}'])) for i in B) / len(B):.0f}%" for s in sorted({r["system"] for r in F.values()})))

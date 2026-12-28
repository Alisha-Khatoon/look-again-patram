"""Search, question answering and scoring. No model here: reading and answering are passed in."""
import html, math, re, collections as C

def plain(s):
    """Same clean-up for every format, so search sees words and numbers, not tags."""
    s = re.sub(r"<style.*?</style>|<script.*?</script>|<head>.*?</head>", " ", s, flags=re.S | re.I)
    s = re.sub(r"</(tr|p|h\d|li|div|table)>|<br\s*/?>", "\n", s, flags=re.I)
    s = html.unescape(re.sub(r"<[a-zA-Z/!][^>]*>", " ", s))
    s = re.sub(r"```\w*", " ", s)
    s = re.sub(r'[|{}\[\]"*#\\$]|:?-{3,}:?', " ", s)
    return "\n".join(re.sub(r"[ \t]+", " ", l).strip() for l in s.splitlines() if l.strip())

def chunks(text, size=180, step=130):
    w = text.split()
    return [" ".join(w[i:i + size]) for i in range(0, max(1, len(w) - (size - step)), step)] if w else [""]

STOP = set("the a an of to in for on and or is was were are be by as at from with that this it its which what how many much did does do has have had between during per than".split())
def words(s):
    s = re.sub(r"(?<=\d),(?=\d)", "", s.lower())
    return [t for t in re.findall(r"[a-z]+|\d+(?:\.\d+)?|[\u0900-\u097f]+", s) if t not in STOP]

class BM25:
    def __init__(self, docs, k=1.5, b=.75):
        self.d = [C.Counter(words(x)) for x in docs]; self.k, self.b = k, b
        self.n = [sum(x.values()) for x in self.d]; self.avg = sum(self.n) / max(1, len(self.n)) or 1
        df = C.Counter(t for x in self.d for t in x); N = len(self.d)
        self.idf = {t: math.log(1 + (N - v + .5) / (v + .5)) for t, v in df.items()}
    def scores(self, q):
        q = words(q)
        return [sum(self.idf.get(t, 0) * d[t] * (self.k + 1) / (d[t] + self.k * (1 - self.b + self.b * n / self.avg)) for t in q if t in d) for d, n in zip(self.d, self.n)]

class Index:
    """pages: {page id: text}. years: {report name: year}, gives a small lift to the report whose year the question names. embed: function(list of str, is_question) -> unit vectors."""
    def __init__(self, pages, years=None, embed=None):
        self.ids = list(pages); self.owner, body = [], []; self.years = years or {}
        for p in self.ids:
            for c in chunks(plain(pages[p])): self.owner.append(p); body.append(c)
        self.bm = BM25(body); self.embed = embed; self.v = embed(body, False) if embed else None
    def rank(self, scores):
        best = {p: -1e9 for p in self.ids}
        for p, s in zip(self.owner, scores): best[p] = max(best[p], float(s))
        return sorted(self.ids, key=lambda p: -best[p])
    def search(self, q):
        lists = [self.rank(self.bm.scores(q))]
        if self.v is not None: lists.append(self.rank(self.v @ self.embed([q], True)[0]))
        s = C.Counter()
        for l in lists:
            for i, p in enumerate(l): s[p] += 1 / (60 + i)      # reciprocal rank fusion
        y = question_year(q)
        if y:
            for p in self.ids: s[p] += YEAR_LIFT * (self.years.get(p.split("/")[0]) == y)
        return [p for p, _ in s.most_common()]

CARD = ("Look at this page and reply with only these four lines:\nCompany: <name of the company the page is about, or UNKNOWN>\n"
        "Report year: <the latest financial year the page reports on, like 2004-05, or UNKNOWN>\nTopics: <section headings on the page>\n"
        "Tables and charts: <what each table or chart on the page shows, or NONE>")
def card_field(card, name):
    m = re.search(name + r"\s*:\s*(.+)", re.sub(r"[*#`]", "", card or ""), re.I); return m.group(1).strip() if m else ""
def year_end(s):
    """2006-07, 2006/2007, 31st March 2007 and FY2007 all become 2007."""
    s = s or ""; m = re.search(r"((?:19|20)\d\d)\s*[-/\u2013]\s*(\d{4}|\d\d)(?!\d)", s)
    if m: return m.group(1)[:2] + m.group(2)[-2:]
    m = re.findall(r"(?:19|20)\d\d", s); return m[-1] if m else ""
YEAR_LIFT = .002        # chosen on the Godfrey Phillips practice reports, not on the ITC test reports
def question_year(q):
    y = {a[:2] + b[-2:] for a, b in re.findall(r"((?:19|20)\d\d)\s*[-/\u2013]\s*(\d{4}|\d\d)(?!\d)", q)}
    y |= set(re.findall(r"(?:19|20)\d\d(?!\s*[-/\u2013]\s*\d)", q)); return max(y) if y else ""
def report_years(cards):
    """Patram names the year on each page. The pages of a report vote, because many pages do not show it."""
    votes = C.defaultdict(C.Counter)
    for p, c in cards.items():
        y = year_end(card_field(c, "Report year")); votes[p.split("/")[0]][y] += bool(y)
    return {d: v.most_common(1)[0][0] for d, v in votes.items() if v}, {d: dict(v) for d, v in votes.items()}

TEXT_Q = ("Below are pages from company reports. Answer the question using only these pages.\n\n{pages}\n\nQuestion: {q}\n\n"
          "Reply in exactly two lines:\nAnswer: <a short answer, in English>\nPage: <letter of the page you used>\n"
          "If the pages do not contain the answer, write Answer: NOT FOUND. Do not guess.")
LOOK_Q = ("{label}Answer the question using only this page.\nQuestion: {q}\n\nReply in one line:\nAnswer: <a short answer, in English>\n"
          "If this page does not contain the answer, or it is about a different company or year than the question, write Answer: NOT FOUND. Do not guess.")
def parse(t):
    m = re.search(r"Answer\s*:\s*(.+)", t or "", re.I); a = (m.group(1) if m else (t or "")).strip().splitlines()
    p = re.search(r"Page\s*:\s*\W*([A-C])\b", t or "", re.I)
    return (a[0].strip() if a else ""), (p.group(1).upper() if p else None)
def not_found(a): return bool(re.search(r"not[ _]?found|not answerable", a or "", re.I)) or not (a or "").strip()

def nums(s):
    s = re.sub(r"\\mathrm|\\text|[$\\{}]", " ", s or ""); s = re.sub(r"(?<=\d),(?=\d)", "", s)
    return [float(x) for x in re.findall(r"\d+(?:\.\d+)?", s)]
def correct(pred, gold, form=""):
    """Strict automatic check. Every number in the gold answer must appear; otherwise most of its words must."""
    if not_found(pred): return False
    if form == "Yes/No": return pred.strip().lower()[:2] == gold.strip().lower()[:2]
    g, p = nums(gold), nums(pred)
    if g: return all(any(abs(a - b) <= max(.006, abs(a) * 1e-6) for b in p) for a in g)
    gw = [w for w in words(gold)]; pw = set(words(pred))
    return bool(gw) and sum(w in pw for w in gw) / len(gw) >= .6

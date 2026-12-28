# Look Again: one page at a time, from the page itself
Patram Innovision Hackathon by BharatGen, Track 2 (Read, then retrieve).

**The finding:** on Indian annual reports, finding the right page was mostly solved. Using it well was not. With the same search, right answers rose from 46% to 63% when Patram 1.5 checked one page at a time and answered from the page image. About half of that gain came from going one page at a time.

**How it works**
1. Patram reads each page as Markdown, with charts written out as tables.
2. Patram names the year on each page. The pages of a report vote, because many pages do not show it.
3. Search joins word matching and meaning, with a small lift for the report whose year the question names.
4. Patram looks at the image of the best page and answers from it. If that page does not hold the answer, it tries the next, up to three. Then it says NOT FOUND.

## Results
| System | Right answers (82) | Right page in top 3 (82) | Showed the correct page (82) | Hindi (15) | Said NOT FOUND when it should (15) |
|---|---|---|---|---|---|
| Tesseract OCR, answer from text | 35% | 95% | 52% | 40% | 93% |
| Patram Markdown, answer from text | 45% | 96% | 40% | 60% | 80% |
| + favour the right year | 46% | 98% | 38% | 67% | 80% |
| + one page at a time, from text (control) | 54% | 98% | 82% | 87% | 93% |
| **+ look at the page image (ours)** | **63%** | **98%** | **88%** | **80%** | **100%** |

Patram writes the answer in every row. With the same search, our method fixed 17 questions and broke 3 (exact sign test, p = 0.003). The step from text to image alone fixed 13 and broke 5 (p = 0.10), so it is promising but not conclusive.

**A fix that did not work:** letting code do the arithmetic gave 60%, and it said NOT FOUND in only 12 of 15 cases where it should. We did not adopt it.

**How answers were marked:** a strict automatic check came first. We then reviewed its marks and changed 32 across all systems; `results/manual.json` gives each reason. With the automatic check alone, the five rows score 35%, 43%, 44%, 49% and 59%.

**Where it fails:** ours still got 30 of 82 wrong, and 20 of those were on the correct page. Common causes were pie chart values, sums and counts. It gave a wrong answer to 34% of benchmark questions, so a person must check important numbers.

**Limits:** three reports from one company, 47 pages. The control test and the arithmetic test were planned after we had seen the main results. The notebook's self-test used one of the 82 questions (B046); no setting was changed after it.

## Check the numbers
`python evaluate.py` scores every saved answer again. No GPU and no extra packages needed.

To run everything from the start, open `track2_background.ipynb` in Kaggle with GPU T4 x2, Internet on and a secret `HF_TOKEN` from an account that accepted the [Patram terms](https://huggingface.co/bharatgenai/Patram1.5-7B). Patram runs in 4-bit, one copy on each GPU. `track2_followup.ipynb` runs the control test and the arithmetic test from the saved page text.

## Test set
- 47 pages: ITC reports for 2005 (13), 2007 (20) and 2010 (14), from [OHR-Bench](https://github.com/opendatalab/OHR-Bench).
- 82 OHR-Bench questions. 27 more were left out before the run; `left_out.json` gives the reason for each.
- 15 of those questions asked in Hindi, and 15 questions whose answer is not in the reports. We wrote these 30.
- Search settings were chosen on two Godfrey Phillips reports, not on the ITC test reports.
- This is a subset of OHR-Bench, so the scores cannot be compared with its published table.

## Files
| File | What it does |
|---|---|
| `core.py` | search, prompts and the answer check |
| `run.py` | reading, answering and saving. It can also compare JSON and HTML, which we did not finish and do not report |
| `followup.py` | the control test and the arithmetic test |
| `make_questions.py` | makes `questions.json` and `left_out.json` |
| `evaluate.py` | prints every result |
| `build_demo.py` | makes `demo.html` from the saved answers |

## Licences
Our code is under the MIT licence. `results/` holds Patram's readings of the benchmark pages, for research use only. OHR-Bench is for research use, and its PDFs are not copied here. Patram 1.5 is Apache 2.0.

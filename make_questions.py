"""Fixes the test questions before any run. Needs the OHR-Bench repository; prints what was left out and why."""
import json, sys, re
R=sys.argv[1]; q=json.load(open(R+"/data/qas_v2.json"))
DOCS={"itc2005":"finance/DUDE_073c5e237cfc190effc8ff2a3b0f7fe5","itc2007":"administration/DUDE_f86d073b0d735ac873a65d906ba82758","itc2010":"finance/DUDE_17bf090664516bca69bc6e6ddc0835ca"}
DROP={}
for k in(19,27,28,52,67,73,78,79,90,92,106,107,108): DROP[k]="repeats another question"
for k in(35,45): DROP[k]="benchmark gives two different answers to the same question"
for k in(37,): DROP[k]="benchmark answer is cut off"
out=[];n=0;left=[]
for name,d in DOCS.items():
    for x in q:
        if x["doc_name"]!=d: continue
        n+=1; why=DROP.get(n)
        if isinstance(x["evidence_page_no"],list) or x["evidence_source"]=="multi": why=why or "needs more than one page"
        if why: left.append((n,why,x["questions"])); continue
        out.append(dict(id=f"B{n:03d}",set="benchmark",source_id=x["ID"],question=x["questions"],answer=x["answers"],form=x["answer_form"],type=x["evidence_source"],page=f"{name}/{x['evidence_page_no']}"))
HI={5:"31 मार्च 2005 को समाप्त वर्ष में ITC Limited के पास appropriation के लिए कुल कितना surplus उपलब्ध था?",
7:"31 मार्च 2005 तक कुल कितने options lapse हुए थे?",
12:"31 मार्च 2005 को समाप्त वर्ष में कंपनी ने कुल कितना कोयला इस्तेमाल किया?",
18:"पाकिस्तान में प्रति वयस्क तंबाकू की खपत कितनी है?",
22:"USA और नेपाल में प्रति वयस्क सिगरेट की खपत कितनी है?",
43:"31 मार्च 2007 को समाप्त वित्तीय वर्ष में Y. C. Deveshwar को कुल कितना remuneration मिला?",
46:"31 मार्च 2007 को कुल शेयरों का कितना प्रतिशत विदेशी कंपनियों (Foreign Companies) के पास था?",
48:"2007 में Employee Stock Option Scheme के special resolution के लिए कुल कितने वैध postal ballot मिले?",
51:"कंपनी की 95वीं Annual General Meeting किस तारीख को हुई थी?",
57:"पिछले दस वर्षों में ITC Group की विदेशी मुद्रा आय का कितना प्रतिशत कृषि निर्यात से आया?",
59:"31 मार्च 2007 को कितने प्रतिशत शेयर physical form में थे?",
87:"वित्तीय वर्ष 2006-07 के लिए ITC Limited के unclaimed dividend का प्रतिशत 31/03/2010 को कितना था?",
89:"ITC Limited के शेयरों का ISIN नंबर क्या है?",
95:"31 मार्च 2010 को NSDL के माध्यम से कितने प्रतिशत शेयर dematerialised form में थे?",
102:"31 मार्च 2010 को NRIs, Foreign Nationals और Bodies Corporate के पास कुल मिलाकर कितने प्रतिशत शेयर थे?"}
by={o["id"]:o for o in out}
for k,t in HI.items():
    b=by[f"B{k:03d}"]; out.append({**b,"id":f"H{k:03d}","set":"hindi","question":t})
NO=["What percentage of ITC's shares were held in physical form as of 31st March 2009?","What percentage of ITC's shares were held in dematerialised form through NSDL as of 31st March 2012?",
"What was the total remuneration received by Y. C. Deveshwar for the financial year ended 31st March, 2012?","What is the total unclaimed dividend amount for the financial year 2012-13 for ITC Limited?",
"What percentage of Godfrey Phillips India Limited's shares were held by Foreign Companies as of 31st March 2007?","What was the average rate per metric ton of coal used by ITC for the year ended 31st March 2007?",
"How many women were employed by ITC as of 31st March 2010?","What is the per capita adult cigarette consumption in Sri Lanka?","What was the highest volume of ITC shares traded on the National Stock Exchange in 2015?",
"What was the date of the 101st Annual General Meeting of the company?","How many stock options had lapsed as of 31st March 2010?","What was the total number of valid postal ballots received by ITC in 2010 for the Employee Stock Option Scheme?",
"What were ITC's total carbon dioxide emissions, in tonnes, in 2009-10?","What is the gross remuneration of the company's Chief Data Officer?","How many Audit Committee meetings were held during the financial year ended 31st March, 2014?"]
out+=[dict(id=f"N{i+1:03d}",set="not_in_reports",source_id=None,question=t,answer="NOT FOUND",form="None",type="none",page=None) for i,t in enumerate(NO)]
json.dump(out,open("questions.json","w"),ensure_ascii=False,indent=1); json.dump(left,open("left_out.json","w"),ensure_ascii=False,indent=1)
import collections as C; print(len(out),C.Counter(o["set"] for o in out),C.Counter(o["type"] for o in out if o["set"]=="benchmark"),C.Counter((o["page"] or "").split("/")[0] for o in out if o["set"]=="benchmark"),"left out",len(left))

"""
Gradi NACRT evaluacijskih pitanja o kurikulumima → data/eval_questions_kurikulumi_DRAFT.json
i provjerava da se svaka fraza iz `relevant_contains` stvarno nalazi u indeksu.

NACRT: pitanja i očekivane odgovore treba ručno provjeriti u PDF-u (stranica u `source_page`,
1-based) prije nego što se koriste u radu. Nakon provjere: preimenovati fajl bez _DRAFT i
postaviti "_meta.status" na "provjereno".

  venv/bin/python scripts/build_curriculum_questions_draft.py
"""
import json
import pickle
import unicodedata
from pathlib import Path

OUT = Path("data/eval_questions_kurikulumi_DRAFT.json")

IT1 = "Kurikulum - Information Technology (prvi ciklus).pdf"
IT2 = "Kurikulum - Information Technology (drugi ciklus).pdf"
GB2 = "Kurikulum - Genetics and Bioengineering (drugi ciklus).pdf"
DEN = "Kurikulum - Dentistry (integrisani studij).pdf"
AR1 = "Kurikulum - Architecture (prvi ciklus).pdf"
AR2 = "Kurikulum - Architecture (drugi ciklus).pdf"
CE1 = "Kurikulum - Civil Engineering (prvi ciklus).pdf"
CE2 = "Kurikulum - Civil Engineering (drugi ciklus).pdf"
MN1 = "Kurikulum - Management (prvi ciklus).pdf"
MN2 = "Kurikulum - Management (drugi ciklus).pdf"
GD2 = "Kurikulum - Graphic Design and Multimedia (drugi ciklus).pdf"
FV1 = "Kurikulum - Film and Video Production (prvi ciklus).pdf"
DC1 = "Kurikulum - Digital Communications and Public Relations (prvi ciklus).pdf"
PS1 = "Pravila studiranja za prvi ciklus.pdf"
IT1_S1 = "Kurikulum - Information Technology (prvi ciklus) - semestar 1.html"
DEN_S3 = "Kurikulum - Dentistry (integrisani studij) - semestar 3.html"
MN1_S6 = [f"Kurikulum - Management (prvi ciklus) - semestar 6 - smjer {t}.html"
          for t in ("Financial Management", "Management", "Marketing Management", "Project Management")]


# Engleske ključne fraze: iste kao bosanske (brojevi, kodovi, engleski nazivi), osim ovih
KEYPHRASES_EN = {"K02": ["360 ECTS", "six (6)"]}


def q(id, bs, en, typo, files, page, contains, expected, keyphrases, difficulty, category, answerable=True):
    return {"id": id, "question_bs": bs, "question_en": en, "question_typo": typo, "answerable": answerable,
            "relevant_files": files, "source_page": page, "relevant_contains": contains,
            "relevant_doc_ids": [], "expected_answer": expected, "answer_keyphrases": keyphrases,
            "answer_keyphrases_en": KEYPHRASES_EN.get(id, keyphrases),
            "difficulty": difficulty, "category": category}


QUESTIONS = [
    # ── Kurikulumi: činjenice iz jednog dokumenta ────────────────────────────
    q("K01", "Koje stručno zvanje dobijam nakon završenog studija stomatologije na IBU?",
      "What professional title do I get after completing the Dentistry programme at IBU?",
      "Koje strucno zvanje dobijam nakon zavrsenog studija stomatologije na IBU?",
      [DEN], 5, ["Master of Dental Medicine"],
      "Diplomirani student stomatologije dobija stručno zvanje Master of Dental Medicine (doktor stomatologije).",
      ["Master of Dental Medicine"], "easy", "kurikulum_zvanje"),
    q("K02", "Koliko traje integrisani studij stomatologije i koliko ECTS bodova nosi?",
      "How long does the integrated Dentistry programme last and how many ECTS credits is it worth?",
      "Koliko traje integrisani studij stomatlogije i koliko ECTS bodova nosi?",
      [DEN], 5, ["with a total of 360 ECTS credits", "over a period of six years"],
      "Studij traje šest godina (12 semestara) i nosi ukupno 360 ECTS bodova.",
      ["360 ECTS", "šest (6)"], "easy", "kurikulum_trajanje"),
    q("K03", "Koliko traje master studij arhitekture?",
      "How long does the Master's programme in Architecture last?",
      "Koliko traje master studij arhitekure?",
      [AR2], 5, ["The program lasts for two years for those who have completed their undergraduate studies with 180 ECTS"],
      "Dvije godine za kandidate s bachelor diplomom od 180 ECTS, odnosno jednu godinu za kandidate s 240 ECTS.",
      ["180 ECTS", "240 ECTS"], "medium", "kurikulum_trajanje"),
    q("K04", "Koji rezultat na IELTS ili TOEFL testu je potreban za upis na master studij Information Technology?",
      "What IELTS or TOEFL score is required for admission to the Information Technology Master's programme?",
      "Koji rezultat na IELTS ili TOEFL testu je potreban za upis na master studij Informaton Technology?",
      [IT2], 14, ["For TOEFL, an overall score of 450"],
      "IELTS ukupno 5, TOEFL ukupno 450 (računarski test 200) ili ekvivalent.",
      ["450"], "medium", "kurikulum_upis"),
    q("K05", "Koji rezultat na TOEFL testu je potreban za upis na master studij Genetics and Bioengineering?",
      "What TOEFL score is required for admission to the Genetics and Bioengineering Master's programme?",
      "Koji rezultat na TOEFL testu je potreban za upis na master studij Genetics and Bioengineering?",
      [GB2], 8, ["for TOEFL an overall score of 180"],
      "TOEFL 180 (računarski test) ili 64 (internet test), odnosno IELTS 5.",
      ["180", "64"], "medium", "kurikulum_upis"),
    q("K06", "Koliko ECTS bodova nosi predmet Fundamentals of Programming na prvom ciklusu Information Technology?",
      "How many ECTS credits is Fundamentals of Programming worth in the Information Technology bachelor programme?",
      "Koliko ECTS bodova nosi predmet Fundamentals of Programing na prvom ciklusu Information Technology?",
      [IT1, IT1_S1], 15, ["Fundamentals of Programming IBU 060 8 ECTS", "IBU 060 Fundamentals of Programming"],
      "8 ECTS; predmet je u prvom semestru prve godine.",
      ["8 ECTS"], "easy", "kurikulum_predmet"),
    q("K07", "Koje obaveze ima student Managementa (prvi ciklus) u šestom semestru i koliko ECTS nose?",
      "What are the obligations of a Management bachelor student in the sixth semester and how many ECTS are they worth?",
      "Koje obaveze ima student Managementa (prvi ciklus) u sestom semestru i koliko ECTS nose?",
      [MN1, *MN1_S6], 5, ["Professional Practice IBU 0001 8 ECTS",
                          "Students earn a total of 8 ECTS hours of academic credit for their internships"],
      "Stručna praksa (Professional Practice) 8 ECTS, bachelor rad (Bachelor Thesis) 10 ECTS i izborni predmeti.",
      ["8 ECTS", "10 ECTS"], "medium", "kurikulum_predmet"),
    q("K08", "Koje opcije master studija nudi Management (MBA) i koliko ECTS nosi svaka?",
      "What Master's (MBA) options does the Management programme offer and how many ECTS is each worth?",
      "Koje opcije master studija nudi Managment (MBA) i koliko ECTS nosi svaka?",
      [MN2], 4, ["IBU offers three tracks in the MBA program"],
      "Tri smjera: dvogodišnji 3+2 s tezom (120 ECTS), jednogodišnji 4+1 bez teze (projekat, 60 ECTS) i jednogodišnji 4+1 s tezom.",
      ["120 ECTS", "60 ECTS"], "hard", "kurikulum_struktura"),
    q("K09", "Koliko ECTS bodova nosi master rad na master studiju arhitekture?",
      "How many ECTS credits is the Master's thesis worth in the Architecture Master's programme?",
      "Koliko ECTS bodova nosi master rad na master studju arhitekture?",
      [AR2], 14, ["IBU 502 Master's thesis 0 0 30"],
      "Master rad (IBU 502) nosi 30 ECTS.",
      ["30 ECTS"], "medium", "kurikulum_predmet"),
    q("K10", "Koje zvanje dobija student nakon završenog prvog ciklusa arhitekture?",
      "What title does a student receive after completing the Architecture bachelor programme?",
      "Koje zvanje dobija student nakon zavrsenog prvog ciklusa arhitekture?",
      [AR1], 8, ["Diploma with the title of Bachelor of Science in Architecture"],
      "Bachelor of Science in Architecture.",
      ["Bachelor of Science in Architecture"], "easy", "kurikulum_zvanje"),
    q("K11", "Koje smjerove (zvanja) nudi prvi ciklus studija Civil Engineering?",
      "Which tracks (degree titles) does the Civil Engineering bachelor programme offer?",
      "Koje smjerove nudi prvi ciklus studija Civil Enginering?",
      [CE1], 4, ["Bachelor of Civil Engineering – Structural engineering (240 ECTS)"],
      "Bachelor of Civil Engineering – Structural engineering, Environmental and water…, Transportation infrastructure engineering; svaki 240 ECTS.",
      ["Structural", "240 ECTS"], "medium", "kurikulum_zvanje"),
    q("K12", "Da li je praksa obavezna na prvom ciklusu Civil Engineering i gdje se obavlja?",
      "Is the internship mandatory in the Civil Engineering bachelor programme and where is it done?",
      "Da li je praksa obavezna na prvom ciklusu Civil Engineering i gdje se obavlja?",
      [CE1], 4, ["internship in both design office and contractor company"],
      "Da — obavezna praksa u dva semestra, u projektantskom birou (design office) i u izvođačkoj firmi (contractor company).",
      ["design office"], "medium", "kurikulum_praksa"),
    q("K13", "Koje zvanje dobija student nakon master studija Graphic Design and Multimedia?",
      "What title does a student receive after the Graphic Design and Multimedia Master's programme?",
      "Koje zvanje dobija student nakon master studija Graphic Desing and Multimedia?",
      [GD2], 8, ["professional title of Master of Graphic Design and Multimedia"],
      "Master of Graphic Design and Multimedia (i za jednogodišnji i za dvogodišnji program).",
      ["Master of Graphic Design and Multimedia"], "easy", "kurikulum_zvanje"),
    q("K14", "Koliko ECTS nosi predmet Pathology I na studiju stomatologije i u kojem je semestru?",
      "How many ECTS is Pathology I worth in the Dentistry programme and in which semester is it taught?",
      "Koliko ECTS nosi predmet Patology I na studiju stomatologije i u kojem je semestru?",
      [DEN, DEN_S3], 14, ["Pathology I / Patologija I DEN 201 8 ECTS", "DEN 201 Pathology I"],
      "8 ECTS, treći semestar (druga godina).",
      ["8 ECTS"], "easy", "kurikulum_predmet"),
    q("K15", "Koje zvanje dobijaju diplomci Digital Communications and Public Relations i koliko ECTS nosi studij?",
      "What title do Digital Communications and Public Relations graduates receive and how many ECTS is the programme?",
      "Koje zvanje dobijaju diplomci Digital Comunications and Public Relations i koliko ECTS nosi studij?",
      [DC1], 4, ["Bachelor of Digital Communications and Public Relations – (240 ECTS)"],
      "Bachelor of Digital Communications and Public Relations, 240 ECTS.",
      ["240 ECTS"], "easy", "kurikulum_zvanje"),

    # ── Multi-hop: odgovor traži dva izvora ──────────────────────────────────
    q("M01", "Koja je razlika u potrebnom TOEFL rezultatu za upis na master Information Technology i master Genetics and Bioengineering?",
      "What is the difference in the required TOEFL score for the Information Technology and Genetics and Bioengineering Master's programmes?",
      "Koja je razlika u potrebnom TOEFL rezultatu za upis na master Information Technology i master Genetics and Bioengineering?",
      [IT2, GB2], None, ["For TOEFL, an overall score of 450", "for TOEFL an overall score of 180"],
      "IT: TOEFL 450 (računarski 200); Genetics and Bioengineering: TOEFL 180 računarski ili 64 internet. Oba traže IELTS 5.",
      ["450", "180"], "hard", "multi_hop"),
    q("M02", "Koliko traje studij stomatologije u poređenju sa standardnim trajanjem prvog ciklusa prema Pravilima studiranja?",
      "How long is the Dentistry programme compared to the standard duration of first-cycle studies under the Study Rules?",
      "Koliko traje studij stomatologije u poredjenju sa standardnim trajanjem prvog ciklusa prema Pravilima studiranja?",
      [DEN, PS1], None, ["with a total of 360 ECTS credits", "traje 3 (tri) odnosno 4 (četiri) godine"],
      "Stomatologija: integrisani studij 6 godina / 360 ECTS; prvi ciklus prema Pravilima: 3 ili 4 godine (180 ili 240 ECTS).",
      ["360", "240"], "hard", "multi_hop"),
    q("M03", "Koliko bodova treba za najnižu prolaznu ocjenu na studiju Information Technology i da li se to slaže s Pravilima studiranja?",
      "How many points are needed for the lowest passing grade in the Information Technology programme, and does it match the Study Rules?",
      "Koliko bodova treba za najnizu prolaznu ocjenu na studiju Information Technology i da li se to slaze s Pravilima studiranja?",
      [IT1, PS1], None, ["meets minimum criteria, carries 55", "zadovoljava minimalne kriterije, nosi 55"],
      "Ocjena 6 (E) za 55–64 boda; kurikulum IT i Pravila studiranja za prvi ciklus se slažu.",
      ["55"], "hard", "multi_hop"),
    q("M04", "Koliko ukupno ECTS bodova nose stručna praksa i bachelor rad u šestom semestru studija Management?",
      "How many ECTS in total are the professional practice and the bachelor thesis worth in the sixth semester of Management?",
      "Koliko ukupno ECTS bodova nose strucna praksa i bachelor rad u sestom semestru studija Management?",
      [MN1, *MN1_S6], None, ["Bachelor Thesis MNG 0445 10 ECTS", "Professional Practice IBU 0001 8 ECTS"],
      "18 ECTS (praksa 8 + bachelor rad 10).",
      ["18"], "hard", "multi_hop"),

    # ── Izvorno engleska pitanja (question_en je original) ───────────────────
    q("E01", "Da li mi treba IELTS certifikat za upis na master Civil Engineering?",
      "Do I need an IELTS certificate to apply for the Civil Engineering Master's programme?",
      "Da li mi treba IELTS certifikat za upis na master Civil Engineering?",
      [CE2], 9, ["proof of English proficiency through IELTS, TOEFL, or similar tests is required"],
      "Da — potreban je dokaz o znanju engleskog (IELTS, TOEFL ili sličan test).",
      ["IELTS"], "easy", "izvorno_en"),
    q("E02", "Koliko ECTS nosi Introduction to Databases and Data Modeling na bachelor studiju IT?",
      "How many ECTS is Introduction to Databases and Data Modeling in the IT bachelor programme?",
      "Koliko ECTS nosi Introduction to Databses and Data Modeling na bachelor studiju IT?",
      [IT1, IT1_S1], 15, ["Introduction to Databases and Data Modeling IT 1001 6 ECTS", "IT 1001 Introduction to Databases"],
      "6 ECTS (prvi semestar).",
      ["6 ECTS"], "easy", "izvorno_en"),
    q("E03", "Koje zvanje dobijam nakon studija Film and Video Production?",
      "What degree do I get after studying Film and Video Production?",
      "Koje zvanje dobijam nakon studija Film and Video Producton?",
      [FV1], 4, ["receives the title of Bachelor in Film and Video Production"],
      "Bachelor in Film and Video Production.",
      ["Bachelor in Film and Video Production"], "easy", "izvorno_en"),

    # ── Bez odgovora (provjereno pretragom cijele baze 2026-12-05) ───────────
    q("KU01", "Koliko iznosi godišnja školarina na studiju stomatologije?",
      "How much is the annual tuition fee for the Dentistry programme?",
      "Koliko iznosi godisnja skolarina na studiju stomatologije?",
      [], None, [], "", [], "unanswerable", "out_of_scope", answerable=False),
    q("KU02", "Da li IBU organizuje ljetnu školu programiranja za studente Information Technology?",
      "Does IBU organise a programming summer school for Information Technology students?",
      "Da li IBU organizuje ljetnu skolu programiranja za studente Information Technology?",
      [], None, [], "", [], "unanswerable", "out_of_scope", answerable=False),
    q("KU03", "Koliko studenata godišnje upiše prvu godinu arhitekture?",
      "How many students enrol in the first year of Architecture each year?",
      "Koliko studenata godisnje upise prvu godinu arhitekture?",
      [], None, [], "", [], "unanswerable", "out_of_scope", answerable=False),
    q("KU04", "Sa kojim univerzitetima studij Graphic Design and Multimedia ima Erasmus razmjenu?",
      "Which universities does the Graphic Design and Multimedia programme have Erasmus exchange with?",
      "Sa kojim univerzitetima studij Graphic Design and Multimedia ima Erasmus razmjenu?",
      [], None, [], "", [], "unanswerable", "out_of_scope", answerable=False),
]


def nfc(s):
    return unicodedata.normalize("NFC", s)


def norm(s):
    return " ".join(nfc(s).lower().split())


def check(stores: dict[str, str]):
    """Za svako pitanje s odgovorom: postoji li bar jedan chunk iz relevant_files s nekom frazom."""
    report = {}
    for name, path in stores.items():
        docs = pickle.load(open(path, "rb"))["docs"]
        by_file = {}
        for d in docs:
            by_file.setdefault(nfc(d.metadata.get("filename", "")), []).append(norm(d.page_content))
        for qq in QUESTIONS:
            if not qq["answerable"]:
                continue
            found = [p for p in qq["relevant_contains"]
                     if any(norm(p) in t for f in qq["relevant_files"] for t in by_file.get(nfc(f), []))]
            report.setdefault(qq["id"], {})[name] = found
    return report


def main():
    stores = {"kb_v2 naive": "kb_v2/store/bm25_naive.pkl", "kb_v2 child": "kb_v2/store/bm25_child.pkl",
              "stari (fixed) naive": "parent_docs_store/bm25_naive.pkl"}
    stores = {k: v for k, v in stores.items() if Path(v).exists()}
    report = check(stores)
    ok = True
    for qid, r in report.items():
        line = " | ".join(f"{k}: {len(v)}/{len(next(q for q in QUESTIONS if q['id'] == qid)['relevant_contains'])}"
                          for k, v in r.items())
        flag = "" if r.get("kb_v2 naive") else "   <-- NIJE PRONAĐENO u kb_v2"
        ok &= bool(r.get("kb_v2 naive"))
        print(f"{qid}: {line}{flag}")
    data = {"_meta": {
        "status": "NACRT — pitanja, stranice i očekivane odgovore treba ručno provjeriti u PDF-u",
        "created": "2026-12-05", "generator": "scripts/build_curriculum_questions_draft.py",
        "source_page": "1-based stranica PDF-a (None = više stranica / HTML)",
        "note": "relevant_contains su provjereni automatski nad indeksom kb_v2; answer_keyphrases su prijedlog "
                "(auto_grade ih traži u odgovoru — za EN odgovore bs fraze ne rade)."},
        "questions": QUESTIONS}
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n{len(QUESTIONS)} pitanja → {OUT}" + ("" if ok else "  (neke fraze nisu pronađene — popraviti!)"))


if __name__ == "__main__":
    main()

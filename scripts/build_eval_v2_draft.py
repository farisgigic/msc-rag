"""
Gradi NACRT dodatnih evaluacijskih pitanja (v2) → data/eval_questions_v2_DRAFT.json
i automatski provjerava da se svaka fraza iz `relevant_contains` stvarno nalazi u indeksu.

Grupe:
  K16–K30  kurikulumi (programi koji ranije nisu bili pokriveni)
  M05–M10  multi-hop (dva različita fajla; dio izvora se RAZLIKUJE, dio kombinuje kurikulum + pravila)
  E04–E15  izvorno engleska pitanja o PRAVILNICIMA (question_en je original)
  KU05–KU14 bez odgovora (dokaz odsustva: regex + broj pogodaka u komentaru i u ABSENCE_CHECKS)
  F01–F10  follow-up parovi za testiranje query rewritinga (polje `history`)

NACRT: pitanja i očekivane odgovore treba ručno provjeriti u PDF-u (stranica u `source_page`,
1-based) prije nego što se koriste u radu. Nakon provjere: preimenovati fajl bez _DRAFT i
postaviti "_meta.status" na "provjereno".

  venv/bin/python scripts/build_eval_v2_draft.py
"""
import json
import pickle
import re
import sys
import unicodedata
from pathlib import Path

OUT = Path("data/eval_questions_v2_DRAFT.json")

# ── Fajlovi (tačni nazivi iz metadata['filename']) ───────────────────────────
EF1 = "Kurikulum - Economics and Finance (prvi ciklus).pdf"
EE1 = "Kurikulum - Electrical and Electronics Engineering (prvi ciklus).pdf"
EE1_S3 = "Kurikulum - Electrical and Electronics Engineering (prvi ciklus) - semestar 3.html"
EE2 = "Kurikulum - Electrical and Electronics Engineering (drugi ciklus).pdf"
IR1 = "Kurikulum - International Relations and European Studies (prvi ciklus).pdf"
IR1_S6 = "Kurikulum - International Relations and European Studies (prvi ciklus) - semestar 6.html"
IR2 = "Kurikulum - International Relations and European Studies (drugi ciklus).pdf"
GB1 = "Kurikulum - Genetics and Bioengineering (prvi ciklus).pdf"
GB1_S6 = "Kurikulum - Genetics and Bioengineering (prvi ciklus) - semestar 6.html"
GB1_S8 = "Kurikulum - Genetics and Bioengineering (prvi ciklus) - semestar 8.html"
GD1 = "Kurikulum - Graphic Design and Multimedia (prvi ciklus).pdf"
FV1 = "Kurikulum - Film and Video Production (prvi ciklus).pdf"
FV1_S7 = "Kurikulum - Film and Video Production (prvi ciklus) - semestar 7.html"
CE2 = "Kurikulum - Civil Engineering (drugi ciklus).pdf"
CE2_S1 = "Kurikulum - Civil Engineering (drugi ciklus) - semestar 1.html"
IT2 = "Kurikulum - Information Technology (drugi ciklus).pdf"
IT2_S1 = "Kurikulum - Information Technology (drugi ciklus) - semestar 1.html"
DEN = "Kurikulum - Dentistry (integrisani studij).pdf"
DEN_S5 = "Kurikulum - Dentistry (integrisani studij) - semestar 5.html"
DEN_S9 = "Kurikulum - Dentistry (integrisani studij) - semestar 9.html"
AR1 = "Kurikulum - Architecture (prvi ciklus).pdf"
AR1_S1 = "Kurikulum - Architecture (prvi ciklus) - semestar 1.html"
PS1 = "Pravila studiranja za prvi ciklus.pdf"
PS2 = "Pravila studiranja za drugi ciklus.pdf"
PS3 = "Pravila studiranja za treći ciklus.pdf"
STIP = "Pravilnik o stipendiranju studenata IBU - 29.09.2025..pdf"
DISC = "Pravilnik o disciplinskoj i materijalnoj odgovornosti studenata IBU - 29.09.2025. - Google Docs.pdf"
BIB = "Pravilnik o biblioteci i bibliotečkoj djelatnosti_IBU.pdf"
KLUB = "Pravilnik o radu studentskih klubova.pdf"
INOS = "Pravilnik o priznavanju inostranih visokoškolskih kvalifikacija.pdf"
BULLY = "ANTI-BULLYING, ANTI-HARASSMENT, AND ANTI-ABUSIVE BEHAVIOR POLICY_IBU (1).pdf"
VOD = "IBU_Studentski_vodic_61ce6fbfba.pdf"


def q(id, bs, en, typo, files, page, contains, expected, keyphrases, keyphrases_en, difficulty, category,
      answerable=True, history=None, history_files=None, history_contains=None):
    d = {"id": id, "question_bs": bs, "question_en": en, "question_typo": typo, "answerable": answerable,
         "relevant_files": files, "source_page": page, "relevant_contains": contains,
         "relevant_doc_ids": [], "expected_answer": expected, "answer_keyphrases": keyphrases,
         "answer_keyphrases_en": keyphrases_en, "difficulty": difficulty, "category": category}
    if history is not None:
        d["history"] = history
        # izvor odgovora iz historije (za provjeru utemeljenosti prvog pitanja)
        d["history_relevant_files"] = history_files or []
        d["history_relevant_contains"] = history_contains or []
    return d


def hist(user, assistant):
    return [{"role": "user", "content": user}, {"role": "assistant", "content": assistant}]


QUESTIONS = [
    # ── Kurikulumi: K16–K30 ──────────────────────────────────────────────────
    q("K16", "Koji je preduslov za predmet Artificial Intelligence in Economics and Finance na studiju Economics and Finance?",
      "What is the prerequisite for the course Artificial Intelligence in Economics and Finance in the Economics and Finance programme?",
      "Koji je preduslov za predmet Artificial Inteligence in Economics and Finance na studiju Economics and Finance?",
      [EF1], 99, ["Prerequisite Course(s) Econometrics for Economics and Finance",
                  "FESS 0054 Course name: ARTIFICIAL INTELLIGENCE IN ECONOMICS AND FINANCE"],
      "Preduslov je Econometrics for Economics and Finance. Predmet FESS 0054 je obavezan, u VI semestru (III godina), 6 ECTS.",
      ["Econometrics for Economics and Finance", "FESS 0054"],
      ["Econometrics for Economics and Finance", "FESS 0054"], "medium", "kurikulum_preduslov"),
    q("K17", "Kako se formira ocjena iz predmeta Principles of Microeconomics (Economics and Finance)?",
      "How is the grade formed in Principles of Microeconomics (Economics and Finance)?",
      "Kako se formira ocjena iz predmeta Principles of Microeconomics (Economics and Finanse)?",
      [EF1], 6, ["Participation Midterm Exam Final Exam 10% 40% 50%"],
      "Učešće (participation) 10%, parcijalni (midterm) ispit 40%, završni (final) ispit 50%.",
      ["10%", "40%", "50%"], ["10%", "40%", "50%"], "medium", "kurikulum_ocjenjivanje"),
    q("K18", "Koliko ECTS nosi Circuit Theory II na bachelor studiju Electrical and Electronics Engineering, u kojem je semestru i koji su preduslovi?",
      "How many ECTS is Circuit Theory II worth in the Electrical and Electronics Engineering bachelor, in which semester is it, and what are the prerequisites?",
      "Koliko ECTS nosi Circuit Theory II na bachelor studiju Electrical and Electronic Engineering, u kojem je semestru i koji su preduslovi?",
      [EE1, EE1_S3], 21, ["EE 201 CIRCUIT THEORY II Level: Undergraduate Year: II Semester: III ECTS Credits: 6",
                          "Prerequisite Course(s) Circuit Theory I Calculus I", "Circuit Theory II EE 201 6 ECTS"],
      "6 ECTS, treći semestar (druga godina); preduslovi su Circuit Theory I i Calculus I.",
      ["6 ECTS", "Circuit Theory I", "Calculus I"], ["6 ECTS", "Circuit Theory I", "Calculus I"],
      "medium", "kurikulum_preduslov"),
    q("K19", "Šta je potrebno za diplomu na bachelor studiju Electrical and Electronics Engineering?",
      "What is required to obtain the diploma in the Electrical and Electronics Engineering bachelor programme?",
      "Šta je potrebno za diplomu na bachelor studiju Electrical and Electronics Enginering?",
      [EE1], 4, ["minimum of 180 ECTS credits", "30 days of approved practical training"],
      "Najmanje 180 ECTS bodova formalne nastave i 30 dana odobrene stručne prakse (trogodišnji bachelor).",
      ["180 ECTS", "30 dana"], ["180 ECTS", "30 days"], "medium", "kurikulum_trajanje"),
    q("K20", "Koje opcije master studija nudi Electrical and Electronics Engineering i koliko ECTS nosi svaka?",
      "Which Master's options does Electrical and Electronics Engineering offer and how many ECTS is each worth?",
      "Koje opcije master studija nudi Electrical and Electronics Engineering i koliko ECTS nosi svaka?",
      [EE2], 3, ["Program with 120 ECTS credits (3+2)", "program with 60 ECTS (4+1)"],
      "Dvogodišnji master od 120 ECTS (3+2) i jednogodišnji master od 60 ECTS (4+1).",
      ["120 ECTS", "60 ECTS"], ["120 ECTS", "60 ECTS"], "medium", "kurikulum_struktura"),
    q("K21", "Koje zvanje dobija student nakon završenog prvog ciklusa International Relations and European Studies?",
      "What degree does a student receive after completing the International Relations and European Studies bachelor programme?",
      "Koje zvanje dobija student nakon zavrsenog prvog ciklusa International Relations and European Studies?",
      [IR1], 5, ["Bachelor of Arts degree in International Relations and European Studies"],
      "Bachelor of Arts degree in International Relations and European Studies.",
      ["Bachelor of Arts"], ["Bachelor of Arts"], "easy", "kurikulum_zvanje"),
    q("K22", "Koliko traje bachelor studij Genetics and Bioengineering i da li je praksa obavezna?",
      "How long is the Genetics and Bioengineering bachelor programme and is an internship mandatory?",
      "Koliko traje bachelor studij Genetics and Bioengeneering i da li je praksa obavezna?",
      [GB1], 3, ["The undergraduate program lasts four years", "students also must have an internship practice"],
      "Studij traje četiri godine; pored laboratorijskih vježbi studenti moraju obaviti i stručnu praksu (internship).",
      ["četiri", "praksa"], ["four", "internship"], "medium", "kurikulum_trajanje"),
    q("K23", "Koje zvanje i koliko ECTS dobija diplomac bachelor studija Graphic Design and Multimedia?",
      "What title and how many ECTS does a graduate of the Graphic Design and Multimedia bachelor programme receive?",
      "Koje zvanje i koliko ECTS dobija diplomac bachelor studija Graphic Desing and Multimedia?",
      [GD1], 4, ["professional title (title): Bachelor in Graphic Design and Multimedia", "the collection of 240 ECTS credits"],
      "Bachelor in Graphic Design and Multimedia, uz 240 ECTS bodova.",
      ["Bachelor in Graphic Design and Multimedia", "240 ECTS"],
      ["Bachelor in Graphic Design and Multimedia", "240 ECTS"], "easy", "kurikulum_zvanje"),
    q("K24", "Koliko traje studij Film and Video Production i koliko ECTS nosi?",
      "How long is the Film and Video Production programme and how many ECTS is it worth?",
      "Koliko traje studij Film and Video Produkcion i koliko ECTS nosi?",
      [FV1], 5, ["The program lasts four years, comprising eight semesters and totaling 240 ECTS credits"],
      "Četiri godine (osam semestara), ukupno 240 ECTS.",
      ["240 ECTS", "četiri"], ["240 ECTS", "four"], "easy", "kurikulum_trajanje"),
    q("K25", "Koji je obavezni predmet u prvom semestru master studija Civil Engineering i koliko ECTS nosi?",
      "Which mandatory course is in the first semester of the Civil Engineering Master's and how many ECTS is it worth?",
      "Koji je obavezni predmet u prvom semestru master studija Civil Enginering i koliko ECTS nosi?",
      [CE2, CE2_S1], 11, ["IBU 501 Scientific Research Methods 3 0 6", "Scientific Research Methods IBU 501 6 ECTS"],
      "Scientific Research Methods (IBU 501), 6 ECTS; ostatak semestra su izborni predmeti (ukupno 30 ECTS).",
      ["Scientific Research Methods", "IBU 501", "6 ECTS"], ["Scientific Research Methods", "IBU 501", "6 ECTS"],
      "medium", "kurikulum_predmet"),
    q("K26", "Moram li objaviti rad da bih branio master tezu na dvogodišnjem masteru Information Technology?",
      "Do I have to publish a paper to defend my thesis in the two-year Information Technology Master's?",
      "Moram li objaviti rad da bih branio master tezu na dvogodisnjem masteru Information Technology?",
      [IT2], 4, ["required to publish a publication in an international conference or journal",
                  "in order to qualify for the thesis defense"],
      "Da — za pristup odbrani teze student mora objaviti rad na međunarodnoj konferenciji ili u časopisu (program 120 ECTS, 4 semestra).",
      ["konferencij", "časopis"], ["conference", "journal"], "medium", "kurikulum_zavrsni_rad"),
    q("K27", "Koliko ECTS nosi Farmakologija (Pharmacology) na studiju stomatologije i u kojem semestru?",
      "How many ECTS is Pharmacology worth in the Dentistry programme and in which semester?",
      "Koliko ECTS nosi Farmakologija na studiju stomatologije i u kojem semstru?",
      [DEN, DEN_S5], 66, ["DEN 304 PHARMACOLOGY Level: Undergraduate Year: III Semester: V ECTS Credits: 6",
                          "Pharmacology / Farmakologija DEN 304 6 ECTS"],
      "6 ECTS, peti semestar (treća godina), predmet DEN 304.",
      ["6 ECTS", "DEN 304"], ["6 ECTS", "DEN 304"], "easy", "kurikulum_predmet"),
    q("K28", "Koliko ECTS nosi Architectural Design I na prvom ciklusu arhitekture?",
      "How many ECTS is Architectural Design I worth in the Architecture bachelor programme?",
      "Koliko ECTS nosi Architectural Desing I na prvom ciklusu arhitekture?",
      [AR1, AR1_S1], 26, ["ARCH 101 ARCHITECTURAL DESIGN I Level: Undergraduate Year: I Semester: I ECTS Credits: 7",
                          "Architectural Design I ARCH 101 7 ECTS"],
      "7 ECTS; obavezan predmet u prvom semestru prve godine (ARCH 101).",
      ["7 ECTS", "ARCH 101"], ["7 ECTS", "ARCH 101"], "easy", "kurikulum_predmet"),
    q("K29", "Koliko ECTS nosi predmet Conflict Prevention na masteru International Relations and European Studies i da li je obavezan?",
      "How many ECTS is Conflict Prevention worth in the International Relations and European Studies Master's and is it mandatory?",
      "Koliko ECTS nosi predmet Conflict Prevension na masteru International Relations and European Studies i da li je obavezan?",
      [IR2], 61, ["IRE 558 Course Title : CONFLICT PREVENTION"],
      "6 ECTS; izborni predmet (IRE 558), I ili II semestar prve godine.",
      ["6 ECTS", "izborni"], ["6 ECTS", "elective"], "medium", "kurikulum_predmet"),
    q("K30", "Koliko ECTS nosi Advanced Clinical Practice I na stomatologiji i u kojem je semestru?",
      "How many ECTS is Advanced Clinical Practice I worth in Dentistry and in which semester is it?",
      "Koliko ECTS nosi Advanced Clinical Practise I na stomatologiji i u kojem je semestru?",
      [DEN, DEN_S9], 119, ["DEN 501 ADVANCED CLINICAL PRACTICE I Level: Undergraduate Year: V Semester: IX ECTS Credits: 10",
                           "Advanced Clinical Practice I / Napredna studentska praksa I DEN 501 10 ECTS"],
      "10 ECTS, deveti semestar (peta godina), DEN 501.",
      ["10 ECTS", "DEN 501"], ["10 ECTS", "DEN 501"], "easy", "kurikulum_predmet"),

    # ── Multi-hop: M05–M10 (dva fajla; fraza iz SVAKOG izvora) ────────────────
    # RAZLIKUJU SE: EEE 3 god./180 ECTS vs GB 4 godine
    q("M05", "Koji bachelor studij traje duže: Electrical and Electronics Engineering ili Genetics and Bioengineering?",
      "Which bachelor programme lasts longer: Electrical and Electronics Engineering or Genetics and Bioengineering?",
      "Koji bachelor studij traje duze: Electrical and Electronics Engineering ili Genetics and Bioengineering?",
      [EE1, GB1], None, ["minimum of 180 ECTS credits", "The undergraduate program lasts four years"],
      "Genetics and Bioengineering traje duže (četiri godine); Electrical and Electronics Engineering je trogodišnji bachelor sa najmanje 180 ECTS.",
      ["180 ECTS", "četiri"], ["180 ECTS", "four"], "hard", "multi_hop"),
    # RAZLIKUJU SE: 12 ECTS vs 10 ECTS
    q("M06", "Koliko ECTS nosi Capstone Film Project I na Film and Video Production, a koliko bachelor rad na International Relations and European Studies?",
      "How many ECTS is Capstone Film Project I in Film and Video Production, and how many is the bachelor thesis in International Relations and European Studies?",
      "Koliko ECTS nosi Capstone Film Project I na Film and Video Production, a koliko bachelor rad na International Relations and European Studies?",
      [FV1, IR1], None, ["FV 401 Capstone Film Project I 2 2 12", "IRE 2310 Bachelor Thesis 0 0 10"],
      "Capstone Film Project I (FV 401) nosi 12 ECTS (VII semestar); Bachelor Thesis na IRES (IRE 2310) nosi 10 ECTS (VI semestar).",
      ["12", "10"], ["12", "10"], "hard", "multi_hop"),
    # KURIKULUM + PRAVILA (2. ciklus): objava rada prije odbrane
    q("M07", "Koliko naučnih radova moram objaviti prije odbrane master teze na IT (3+2) i gdje, prema kurikulumu i Pravilima studiranja za drugi ciklus?",
      "How many papers must I publish before defending my IT Master's thesis (3+2) and where, according to the curriculum and the second-cycle Study Rules?",
      "Koliko naucnih radova moram objaviti prije odbrane master teze na IT (3+2) i gdje, prema kurikulumu i Pravilima studiranja za drugi ciklus?",
      [IT2, PS2], None, ["required to publish a publication in an international conference or journal",
                         "jedan naučni rad iz naučne oblasti završnog rada objavljen ili prihvaćen"],
      "Jedan naučni rad iz oblasti završnog rada, objavljen ili prihvaćen u indeksiranom časopisu ili na međunarodnoj naučnoj konferenciji (Fakultet za inžinjering, prirodne i medicinske nauke, program 3+2). Kurikulum IT to potvrđuje (objava na međunarodnoj konferenciji ili u časopisu).",
      ["jedan", "konferencij", "časopis"], ["one", "conference", "journal"], "hard", "multi_hop"),
    # KURIKULUM + PRAVILA (1. ciklus): trajanje prakse + evidencija prakse
    q("M08", "Koliko dana stručne prakse treba za diplomu na Electrical and Electronics Engineering i šta prema Pravilima studiranja moram evidentirati tokom prakse?",
      "How many days of practical training are required for the Electrical and Electronics Engineering diploma, and what must I record during the internship according to the Study Rules?",
      "Koliko dana strucne prakse treba za diplomu na Electrical and Electronics Engineering i sta prema Pravilima studiranja moram evidentirati tokom prakse?",
      [EE1, PS1], None, ["30 days of approved practical training", "podaci o poslodavcu, opis poslova"],
      "30 dana odobrene prakse; student vodi evidenciju koju predočava predmetnom profesoru, a u nju se unose podaci o poslodavcu, opis poslova, podaci o mentorstvu i stečenim vještinama.",
      ["30 dana", "poslodavc", "mentorstv"], ["30 days", "employer", "mentor"], "hard", "multi_hop"),
    # SLAŽU SE: Data Science FENMS 510 = 8 ECTS u oba kurikuluma
    # (tabela predmeta u IT2 PDF-u nije u tekstu indeksa, zato se za IT koristi HTML sažetak)
    q("M09", "Da li predmet Data Science (FENMS 510) nosi isti broj ECTS na masteru Information Technology i na masteru Civil Engineering?",
      "Is Data Science (FENMS 510) worth the same number of ECTS in the Information Technology Master's and the Civil Engineering Master's?",
      "Da li predmet Data Science (FENMS 510) nosi isti broj ECTS na masteru Information Technology i na masteru Civil Enginering?",
      [IT2_S1, CE2], None, ["Data Science FENMS 510 8 ECTS", "FENMS 510 Data Science General Course 3 0 8"],
      "Da — u oba programa nosi 8 ECTS (na IT masteru je u prvom semestru; na Civil Engineering je na listi općih izbornih predmeta).",
      ["8 ECTS", "FENMS 510"], ["8 ECTS", "FENMS 510"], "hard", "multi_hop"),
    # SLAŽU SE: oba mastera 120 ECTS (2 god.) ili 60 ECTS (1 god.)
    q("M10", "Imaju li masteri Electrical and Electronics Engineering i Information Technology iste opcije trajanja i ECTS?",
      "Do the Electrical and Electronics Engineering and Information Technology Master's programmes have the same duration and ECTS options?",
      "Imaju li masteri Electrical and Electronics Engineering i Information Tehnology iste opcije trajanja i ECTS?",
      [EE2, IT2], None, ["Program with 120 ECTS credits (3+2)", "120 ECTS credits (2 years program with 4 semesters)"],
      "Da — oba nude dvogodišnji program od 120 ECTS i jednogodišnji program od 60 ECTS.",
      ["120 ECTS", "60 ECTS"], ["120 ECTS", "60 ECTS"], "hard", "multi_hop"),

    # ── Izvorno engleska pitanja o pravilnicima: E04–E15 ──────────────────────
    q("E04", "Imam stipendiju, ali moram prvo pohađati Pripremnu školu engleskog jezika. Zadržavam li stipendiju i šta ako ne položim završni test?",
      "I have a scholarship but I have to attend the English Preparatory School first. Do I keep my scholarship, and what happens if I fail the final test?",
      "Imam stipendiju, ali moram prvo pohadjati Pripremnu skolu engleskog jezika. Zadrzavam li stipendiju i sta ako ne polozim zavrsni test?",
      [STIP], 12, ["zadržava ulaznu stipendiju za prvu godinu pohađanja Pripremne škole",
                   "ulazna stipendija se umanjuje za iznos od 20%"],
      "Da, stipendija se zadržava za prvu godinu Pripremne škole; ako student ne položi završni test na kraju drugog semestra, ulazna stipendija se umanjuje za 20%.",
      ["20%"], ["20%"], "medium", "izvorno_en"),
    q("E05", "Na kojem jeziku se izvodi nastava na bachelor studiju na IBU?",
      "What language are bachelor classes taught in at IBU?",
      "Na kojem jeziku se izvodi nastava na bachelor studiju na IBU?",
      [PS1], 6, ["izvodi se na engleskom jeziku i/ili bosanskom/hrvatskom/srpskom"],
      "Na engleskom i/ili bosanskom/hrvatskom/srpskom jeziku; izuzetak je smjer Turski jezik i književnost (Odsjek za orijentalnu filologiju) gdje je nastava na turskom.",
      ["engleskom", "turskom"], ["English", "Turkish"], "easy", "izvorno_en"),
    q("E06", "Koje disciplinske mjere mogu dobiti za lakšu disciplinsku povredu?",
      "What disciplinary measures can I get for a minor disciplinary offence?",
      "Koje disciplinske mjere mogu dobiti za laksu disciplinsku povredu?",
      [DISC], 7, ["a) usmena opomena; b) javna opomena", "c) opomena pred isključenje"],
      "Usmena opomena, javna opomena (na oglasnoj tabli Univerziteta) i opomena pred isključenje.",
      ["usmena opomena", "javna opomena", "opomena pred isključenje"],
      ["oral warning", "public warning", "warning before expulsion"], "medium", "izvorno_en"),
    q("E07", "U kojem roku mogu uložiti žalbu na disciplinsku odluku i koliko komisija ima vremena da odluči?",
      "How long do I have to appeal a disciplinary decision, and how long does the committee have to decide?",
      "U kojem roku mogu uloziti zalbu na disciplinsku odluku i koliko komisija ima vremena da odluci?",
      [DISC], 14, ["Žalba se izjavljuje u roku od osam (8) dana", "odlučuje o žalbi u roku od petnaest (15) dana"],
      "Žalba se izjavljuje u roku od 8 dana od dostavljanja prvostepene odluke; drugostepena komisija odlučuje u roku od 15 dana.",
      ["8 dana", "15 dana"], ["8 days", "15 days"], "medium", "izvorno_en"),
    q("E08", "Da li je prepisivanje na ispitu teža disciplinska povreda i šta mi se može desiti?",
      "Is cheating on an exam considered a serious disciplinary offence, and what can happen to me?",
      "Da li je prepisivanje na ispitu teza disciplinska povreda i sta mi se moze desiti?",
      [DISC], 5, ["varanje na ispitu (prepisivanje)", "Teže disciplinske povrede učinjene na fakultetu"],
      "Da — varanje (prepisivanje) na ispitu je teža povreda; mjere mogu biti zabrana polaganja ispita u jednom ili više rokova, oduzimanje/smanjenje stipendije, suspenzija ili isključenje sa studija.",
      ["teža", "isključenje"], ["serious", "expulsion"], "medium", "izvorno_en"),
    q("E09", "Da li stipendija IBU pokriva smještaj i hranu?",
      "Does the IBU scholarship cover accommodation and food?",
      "Da li stipendija IBU pokriva smjestaj i hranu?",
      [STIP], 2, ["troškovi za smještaj, ishranu, prijevoz"],
      "Ne — stipendija je popust na školarinu i ne uključuje troškove smještaja, ishrane, prijevoza ni školskog pribora.",
      ["smještaj", "ishran"], ["accommodation", "food"], "easy", "izvorno_en"),
    q("E10", "Prelazim na master na IBU s drugog univerziteta. Kolika je najveća stipendija koju mogu dobiti?",
      "I'm transferring to a Master's programme at IBU from another university. What is the maximum scholarship I can get?",
      "Prelazim na master na IBU s drugog univerziteta. Kolika je najveca stipendija koju mogu dobiti?",
      [STIP], 12, ["ograničenje maksimalne ulazne stipendije/popusta na školarinu na iznos od 40%"],
      "Najviše 40% cijene školarine (prema kriterijima iz člana 7).",
      ["40%"], ["40%"], "medium", "izvorno_en"),
    q("E11", "Šta se dešava sa troškovima ako ne odbranim master rad u predviđenom roku?",
      "What happens to fees if I don't defend my Master's thesis within the expected time?",
      "Sta se desava sa troskovima ako ne odbranim master rad u predvidjenom roku?",
      [STIP], 13, ["magistarski rad nije odbranjen u roku predviđenom studijskim programom"],
      "Za svaki sljedeći semestar plaća se registracija semestra od 1.000,00 KM (za magistarski projekat 500,00 KM).",
      ["1.000", "KM"], ["1,000", "KM"], "hard", "izvorno_en"),
    q("E12", "Koliko studenata je potrebno da se osnuje novi studentski klub?",
      "How many students are needed to start a new student club?",
      "Koliko studenata je potrebno da se osnuje novi studenski klub?",
      [KLUB], 4, ["Klub može osnovati najmanje 10 (deset) redovnih studenata"],
      "Najmanje 10 redovnih studenata Univerziteta sa zajedničkim interesom; postupak počinje registracijskom formom.",
      ["10"], ["10"], "easy", "izvorno_en"),
    q("E13", "Priznajem inostranu diplomu na IBU — koliko imam vremena da dopunim nepotpun zahtjev i mogu li se žaliti na rješenje?",
      "I'm getting my foreign degree recognised at IBU — how long do I have to complete an incomplete application, and can I appeal the decision?",
      "Priznajem inostranu diplomu na IBU — koliko imam vremena da dopunim nepotpun zahtjev i mogu li se zaliti na rjesenje?",
      [INOS], 7, ["za upotpunjavanje zahtjeva", "Senatu univerziteta u roku od 15 dana"],
      "Za upotpunjavanje zahtjeva ostavlja se najviše 30 dana; protiv prvostepenog rješenja žalba se podnosi Senatu u roku od 15 dana od prijema rješenja.",
      ["30 dana", "15 dana", "Senat"], ["30 days", "15 days", "Senate"], "hard", "izvorno_en"),
    q("E14", "Strani sam državljanin — mogu li se upisati na doktorski studij pod istim uslovima kao domaći studenti?",
      "I'm a foreign citizen — can I enrol in the doctoral programme under the same conditions as local students?",
      "Strani sam drzavljanin — mogu li se upisati na doktorski studij pod istim uslovima kao domaci studenti?",
      [PS3], 6, ["Strani državljani imaju pravo upisa na studij trećeg ciklusa pod jednakim uslovima"],
      "Da — strani državljani imaju pravo upisa na treći ciklus pod jednakim uslovima kao državljani BiH, u skladu sa Zakonom.",
      ["jednakim uslovima"], ["same conditions"], "easy", "izvorno_en"),
    q("E15", "Mogu li anonimno prijaviti vršnjačko nasilje (bullying) i kome se prijava podnosi?",
      "Can I report bullying anonymously, and to whom are reports submitted?",
      "Mogu li anonimno prijaviti vrsnjacko nasilje (buling) i kome se prijava podnosi?",
      [BULLY], 8, ["every effort will be made to handle issues sensitively",
                   "Office for Human Resources or the Student Affairs Office"],
      "Anonimnost se ne može uvijek garantovati, ali će se nastojati slučaj voditi diskretno i, kad je moguće, anonimno; prijave se podnose Uredu za ljudske resurse ili Studentskoj službi (Student Affairs Office).",
      ["anonimn", "Studentsk"], ["anonym", "Student Affairs"], "medium", "izvorno_en"),

    # ── Bez odgovora: KU05–KU14 (dokaz odsustva u ABSENCE_CHECKS ispod) ───────
    # regex r'boravišn|\bviz[aeu]\b|\bvisa\b|residence permit' → 0 pogodaka
    q("KU05", "Pomaže li IBU stranim studentima pri dobijanju vize i boravišne dozvole?",
      "Does IBU help international students obtain a visa and residence permit?",
      "Pomaze li IBU stranim studentima pri dobijanju vize i boravisne dozvole?",
      [], None, [], "", [], [], "unanswerable", "out_of_scope", answerable=False),
    # regex r'double degree|dual degree|dvojn[a-z]* diplom|joint degree|zajedničk[a-z]* diplom' → 2 pogotka
    # (Pravila 2. i 3. ciklus: "Univerzitet može realizirati program za sticanje dvojnih ili zajedničkih
    # diploma" — samo opća mogućnost, nijedan partner ni program nije naveden)
    q("KU06", "Sa kojim stranim univerzitetom IBU trenutno ima program dvojne diplome za studij Management?",
      "Which foreign university does IBU currently run a double-degree programme with for Management?",
      "Sa kojim stranim univerzitetom IBU trenutno ima program dvojne diplome za studij Managment?",
      [], None, [], "", [], [], "unanswerable", "out_of_scope", answerable=False),
    # regex r'januar[a-z]* 2027|january 2027|ispitn[a-z]* rok[a-z]*.{0,30}2027' → 0 pogodaka
    # (r'2027' → 8 pogodaka, svi "2026/2027" / "2026-2027 Academic year" u listama izbornih predmeta — ne odgovaraju)
    q("KU07", "Kojeg datuma počinje januarski ispitni rok 2027. godine?",
      "On what date does the January 2027 exam period start?",
      "Kojeg datuma pocinje januarski ispitni rok 2027. godine?",
      [], None, [], "", [], [], "unanswerable", "out_of_scope", answerable=False),
    # regex r'equipment rental|iznajmljivanj|rent(al)? (of )?(camera|equipment)|posudb[a-z]* (kamer|opreme)'
    # → 2 pogotka (GD master literatura; Pravilnik o stipendiranju "kupovina ili iznajmljivanje knjiga") — ne odgovaraju
    q("KU08", "Mogu li studenti Film and Video Production besplatno iznajmiti kameru i opremu za snimanje?",
      "Can Film and Video Production students borrow cameras and filming equipment for free?",
      "Mogu li studenti Film and Video Production besplatno iznajmiti kameru i opremu za snimanje?",
      [], None, [], "", [], [], "unanswerable", "out_of_scope", answerable=False),
    # regex r'nostrifikacij|naknad|\bKM\b' unutar Pravilnika o priznavanju inostranih kvalifikacija → 4 pogotka:
    # "potvrda o uplati naknade za troškove postupka" i "Visina naknade ... utvrđuje se posebnom odlukom" — iznos NIJE naveden
    q("KU09", "Koliko KM košta priznavanje inostrane diplome na IBU?",
      "How much (in KM) does the recognition of a foreign diploma cost at IBU?",
      "Koliko KM kosta priznavanje inostrane diplome na IBU?",
      [], None, [], "", [], [], "unanswerable", "out_of_scope", answerable=False),
    # regex r'helpdesk|help desk|IT podršk|IT support|tehničk[a-z]* podršk' → 2 pogotka
    # (FV kurikulum "when it supports story"; Pravilnik o biblioteci "tehnička podrška" općenito) — ne odgovaraju
    q("KU10", "Koji je broj telefona IT helpdeska ako ne mogu pristupiti SIS-u?",
      "What is the IT helpdesk phone number if I can't access SIS?",
      "Koji je broj telefona IT helpdeska ako ne mogu pristupit SIS-u?",
      [], None, [], "", [], [], "unanswerable", "out_of_scope", answerable=False),
    # regex r'kvot[aei]|quota|broj (upisnih )?mjesta|number of (available )?(places|seats)' → 4 pogotka
    # (Architecture "Quotations on architecture"; stipendiranje "popunjenost studentskih kvota") — broj mjesta nije naveden
    q("KU11", "Koliko upisnih mjesta ima master studij Civil Engineering ove godine?",
      "How many places are available in the Civil Engineering Master's programme this year?",
      "Koliko upisnih mjesta ima master studij Civil Engineering ove godine?",
      [], None, [], "", [], [], "unanswerable", "out_of_scope", answerable=False),
    # regex r'instrument[a-z]* (kit|set)|komplet instrument|dental kit' → 0 pogodaka
    q("KU12", "Da li studenti stomatologije dobijaju komplet stomatoloških instrumenata od fakulteta ili ga moraju kupiti sami?",
      "Do Dentistry students receive a dental instrument kit from the faculty or do they have to buy it themselves?",
      "Da li studenti stomatologije dobijaju komplet stomatoloskih instrumenata od fakulteta ili ga moraju kupiti sami?",
      [], None, [], "", [], [], "unanswerable", "out_of_scope", answerable=False),
    # regex r'vrtić|čuvanj[a-z]* djece|child ?care|kindergarten|daycare|jaslic' → 1 pogodak
    # (Architecture literatura "Schools and Kindergartens: A Design Manual") — ne odgovara
    q("KU13", "Ima li IBU vrtić ili čuvanje djece za studente koji su roditelji?",
      "Does IBU offer a kindergarten or childcare for students who are parents?",
      "Ima li IBU vrtic ili cuvanje djece za studente koji su roditelji?",
      [], None, [], "", [], [], "unanswerable", "out_of_scope", answerable=False),
    # regex r'(promocij[a-z]*|graduation ceremony|dodjel[a-z]* diploma).{0,80}(2026|2027)' → 0 pogodaka
    # (Pravila samo kažu da "Godišnja promocija ... ima isključivo svečani karakter", bez datuma)
    q("KU14", "Kada je tačno svečana promocija diplomanata u 2027. godini?",
      "When exactly is the graduation ceremony in 2027?",
      "Kada je tacno svecana promocija diplomanata u 2027. godini?",
      [], None, [], "", [], [], "unanswerable", "out_of_scope", answerable=False),

    # ── Follow-up parovi: F01–F10 (polja se odnose na FOLLOW-UP pitanje) ─────
    q("F01", "A nakon mastera?",
      "And after the Master's?",
      "A nakon mastra?",
      [IR2], 6, ["Master of Arts degree in International Relations and European Studies"],
      "Nakon master studija International Relations and European Studies dobija se zvanje Master of Arts degree in International Relations and European Studies.",
      ["Master of Arts"], ["Master of Arts"], "medium", "follow_up",
      history=hist("Koje zvanje dobija student nakon bachelor studija International Relations and European Studies?",
                   "Bachelor of Arts degree in International Relations and European Studies."),
      history_files=[IR1], history_contains=["Bachelor of Arts degree in International Relations and European Studies"]),
    q("F02", "A na doktorskom?",
      "And for the doctoral programme?",
      "A na doktorskom",
      [VOD], 8, ["300 KM za treći ciklus studija"],
      "Za treći ciklus (doktorski studij) naknada za mirovanje (zaleđivanje) iznosi 300 KM.",
      ["300 KM"], ["300 KM"], "medium", "follow_up",
      history=hist("Koliko košta zaleđivanje (mirovanje) studija na prvom ciklusu?",
                   "Naknada iznosi 100 KM; zahtjev se podnosi tokom prve tri sedmice."),
      history_files=[VOD], history_contains=["Naknade iznose 100 KM za prvi ciklus studija"]),
    q("F03", "A za doktorande?",
      "And for doctoral students?",
      "A za doktorante?",
      [STIP], 6, ["Maksimalan iznos stipendije za studente trećeg ciklusa studija može iznositi 30%"],
      "Za studente trećeg ciklusa maksimalna stipendija iznosi 30%.",
      ["30%"], ["30%"], "medium", "follow_up",
      history=hist("Kolika je maksimalna stipendija za master studente?", "Najviše 60%."),
      history_files=[STIP], history_contains=["Maksimalan iznos stipendije za studente drugog ciklusa studija može iznositi 60%"]),
    q("F04", "A koji su preduslovi za taj predmet?",
      "And what are the prerequisites for that course?",
      "A koji su preduslovi za taj predmt?",
      [EF1], 82, ["Prerequisite Course(s) Probability and Statistics Quantitative Methods"],
      "Preduslovi za Econometrics for Economics and Finance su Probability and Statistics i Quantitative Methods.",
      ["Probability and Statistics", "Quantitative Methods"], ["Probability and Statistics", "Quantitative Methods"],
      "medium", "follow_up",
      history=hist("Koliko ECTS nosi Econometrics for Economics and Finance i u kojem je semestru?",
                   "6 ECTS, šesti semestar (treća godina), predmet FESS 1046."),
      history_files=[EF1], history_contains=["FESS 1046 Course name: ECONOMETRICS FOR ECONOMICS AND FINANCE Level: Under graduate Year: III Semester: VI ECTS Credits: 6"]),
    q("F05", "A na koliko dana?",
      "And for how many days?",
      "A na kolko dana?",
      [BIB], 14, ["rok posudbe je 15 dana", "rok posudbe može biti 20 dana"],
      "Za popularne/tražene naslove rok posudbe je 15 dana, a za manje tražene naslove ili knjige s više primjeraka do 20 dana.",
      ["15 dana", "20 dana"], ["15 days", "20 days"], "medium", "follow_up",
      history=hist("Koliko knjiga mogu istovremeno posuditi iz univerzitetske biblioteke?", "Najviše tri knjige istovremeno."),
      history_files=[BIB], history_contains=["može posuditi najviše tri knjige istovremeno"]),
    q("F06", "A Post production I?",
      "And Post production I?",
      "A Post produkcion I?",
      [FV1, FV1_S7], 9, ["FV 405 Post production I 2 2 8", "Post production I FV 405 8 ECTS"],
      "Post production I (FV 405) nosi 8 ECTS, također u sedmom semestru.",
      ["8 ECTS", "FV 405"], ["8 ECTS", "FV 405"], "medium", "follow_up",
      history=hist("Koliko ECTS nosi Capstone Film Project I na Film and Video Production?",
                   "12 ECTS, sedmi semestar (FV 401)."),
      history_files=[FV1, FV1_S7], history_contains=["FV 401 Capstone Film Project I 2 2 12", "Capstone Film Project I FV 401 12 ECTS"]),
    q("F07", "A ako imam 240 ECTS?",
      "And if I have 240 ECTS?",
      "A ako imam 240 ects?",
      [CE2], 4, ["or one year for those who have completed their undergraduate studies with 240 ECTS"],
      "Sa bachelor diplomom od 240 ECTS master Civil Engineering traje jednu godinu.",
      ["jednu godinu", "240 ECTS"], ["one year", "240 ECTS"], "medium", "follow_up",
      history=hist("Koliko traje master Civil Engineering ako imam bachelor od 180 ECTS?", "Dvije godine."),
      history_files=[CE2], history_contains=["The program lasts for two years for those who have completed their undergraduate studies with 180 ECTS"]),
    q("F08", "A za težu?",
      "And for a serious one?",
      "A za tezu?",
      [STIP], 12, ["ako se radi o težoj disciplinskoj povredi, studentu se umanjuje stipendija u iznosu do 20%"],
      "Za težu disciplinsku povredu stipendija se umanjuje do 20%.",
      ["20%"], ["20%"], "medium", "follow_up",
      history=hist("Koliko mi se smanjuje stipendija ako počinim lakšu disciplinsku povredu?", "Do 10%."),
      history_files=[STIP], history_contains=["ako se radi o lakšoj disciplinskoj povredi, studentu se umanjuje stipendija u iznosu do 10%"]),
    q("F09", "A Genetics and Bioengineering Project?",
      "And the Genetics and Bioengineering Project?",
      "A Genetics and Bioengineering Projekt?",
      [GB1, GB1_S8], 77, ["GB 406 GENETICS AND BIOENGINEERING PROJECT Level: Undergraduate Year: IV Semester: VIII ECTS Credits: 10",
                          "Genetics and Bioengineering Project GB 406 10 ECTS"],
      "Genetics and Bioengineering Project (GB 406) nosi 10 ECTS i u osmom je semestru (četvrta godina).",
      ["10 ECTS", "GB 406"], ["10 ECTS", "GB 406"], "medium", "follow_up",
      history=hist("Koliko ECTS nosi Forensic Genetics na bachelor studiju Genetics and Bioengineering?",
                   "5 ECTS, šesti semestar (GB 306)."),
      history_files=[GB1, GB1_S6], history_contains=["GB 306 FORENSIC GENETICS Level: Undergraduate Year: III Semester: VI ECTS Credits: 5",
                                                     "Forensic Genetics GB 306 5 ECTS"]),
    q("F10", "A na masteru?",
      "And for the Master's?",
      "A na mastru?",
      [VOD], 7, ["odnosno 150 KM za drugi i treći ciklus"],
      "Za drugi (i treći) ciklus naknada za diplomu iznosi 150 KM.",
      ["150 KM"], ["150 KM"], "medium", "follow_up",
      history=hist("Koliko se plaća izdavanje diplome na prvom ciklusu?", "100 KM, uz predaju obrasca za diplomiranje."),
      history_files=[VOD], history_contains=["platiti naknadu od 100 KM za prvi ciklus studija"]),
]

# ── Dokaz odsustva za pitanja bez odgovora (pretraga SVIH chunkova kb_v2 naive) ──
# id: (regex, ograničenje na fajl (podstring ili None), očekivani broj pogodaka, objašnjenje)
ABSENCE_CHECKS = {
    "KU05": (r"boravišn|\bviz[aeu]\b|\bvisa\b|residence permit", None, 0, "nema pogodaka"),
    "KU06": (r"double degree|dual degree|dvojn[a-z]* diplom|joint degree|zajedničk[a-z]* diplom", None, 2,
             "Pravila 2./3. ciklus: samo opća mogućnost dvojnih/zajedničkih diploma, bez partnera"),
    "KU07": (r"januar[a-z]* 2027|january 2027|ispitn[a-z]* rok[a-z]*.{0,30}2027", None, 0, "nema pogodaka"),
    "KU07b": (r"2027", None, 8, "samo '2026/2027' u listama izbornih predmeta (EF, IRES, Management)"),
    "KU08": (r"equipment rental|iznajmljivanj|rent(al)? (of )?(camera|equipment)|posudb[a-z]* (kamer|opreme)", None, 2,
             "GD master literatura + stipendiranje (iznajmljivanje knjiga) — ne odgovaraju"),
    "KU09": (r"nostrifikacij|naknad|\bKM\b", "inostranih", 4,
             "naknada postoji, ali se iznos utvrđuje posebnom odlukom — iznos nije u bazi"),
    "KU10": (r"helpdesk|help desk|IT podršk|IT support|tehničk[a-z]* podršk", None, 2,
             "FV kurikulum ('supports story') + biblioteka ('tehnička podrška') — ne odgovaraju"),
    "KU11": (r"kvot[aei]|quota|broj (upisnih )?mjesta|number of (available )?(places|seats)", None, 4,
             "'Quotations on architecture' + 'popunjenost studentskih kvota' — broj mjesta nije naveden"),
    "KU12": (r"instrument[a-z]* (kit|set)|komplet instrument|dental kit", None, 0, "nema pogodaka"),
    "KU13": (r"vrtić|čuvanj[a-z]* djece|child ?care|kindergarten|daycare|jaslic", None, 1,
             "literatura 'Schools and Kindergartens' u kurikulumu arhitekture — ne odgovara"),
    "KU14": (r"(promocij[a-z]*|graduation ceremony|dodjel[a-z]* diploma).{0,80}(2026|2027)", None, 0, "nema pogodaka"),
}


def nfc(s):
    return unicodedata.normalize("NFC", s)


def norm(s):
    return " ".join(nfc(s).lower().split())


def load_by_file(path):
    docs = pickle.load(open(path, "rb"))["docs"]
    by_file = {}
    for d in docs:
        by_file.setdefault(nfc(d.metadata.get("filename", "")), []).append(norm(d.page_content))
    return docs, by_file


def found_phrases(phrases, files, by_file):
    return [p for p in phrases if any(norm(p) in t for f in files for t in by_file.get(nfc(f), []))]


def main():
    stores = {"kb_v2 naive": "kb_v2/store/bm25_naive.pkl", "kb_v2 child": "kb_v2/store/bm25_child.pkl",
              "stari (fixed) naive": "parent_docs_store/bm25_naive.pkl"}
    stores = {k: v for k, v in stores.items() if Path(v).exists()}
    loaded = {k: load_by_file(v) for k, v in stores.items()}
    naive_docs, naive = loaded["kb_v2 naive"]

    ok = True
    ids = [x["id"] for x in QUESTIONS]
    if len(ids) != len(set(ids)):
        print("DUPLIKAT ID-a!"); ok = False

    print("── Provjera relevant_contains ──")
    for qq in QUESTIONS:
        if not qq["answerable"]:
            continue
        parts = []
        for name, (_, by_file) in loaded.items():
            parts.append(f"{name}: {len(found_phrases(qq['relevant_contains'], qq['relevant_files'], by_file))}"
                         f"/{len(qq['relevant_contains'])}")
        flags = []
        if not found_phrases(qq["relevant_contains"], qq["relevant_files"], naive):
            flags.append("NIJE PRONAĐENO u kb_v2")
        missing_files = [f for f in qq["relevant_files"] if nfc(f) not in naive]
        if missing_files:
            flags.append(f"nepoznat fajl: {missing_files}")
        if qq["category"] == "multi_hop":
            srcs = {nfc(f) for f in qq["relevant_files"]}
            if len(srcs) < 2:
                flags.append("multi_hop treba 2 fajla")
            for f in qq["relevant_files"]:
                if not found_phrases(qq["relevant_contains"], [f], naive):
                    flags.append(f"nema fraze za fajl {f}")
        if "history" in qq:
            hf = found_phrases(qq["history_relevant_contains"], qq["history_relevant_files"], naive)
            parts.append(f"history: {len(hf)}/{len(qq['history_relevant_contains'])}")
            if not hf:
                flags.append("history odgovor NIJE utemeljen")
        ok &= not flags
        print(f"{qq['id']}: " + " | ".join(parts) + ("   <-- " + "; ".join(flags) if flags else ""))

    print("\n── Dokaz odsustva (bez odgovora) ──")
    texts = [(nfc(d.metadata.get("filename", "")), " ".join(nfc(d.page_content).split())) for d in naive_docs]
    for qid, (rx, ffilter, expected, why) in ABSENCE_CHECKS.items():
        pat = re.compile(rx, re.I)
        n = sum(1 for f, t in texts if (ffilter is None or ffilter in f) and pat.search(t))
        flag = "" if n == expected else f"   <-- očekivano {expected}"
        ok &= n == expected
        print(f"{qid}: {n} chunk(ova) za /{rx}/ — {why}{flag}")

    from collections import Counter
    print("\nPo grupama:", dict(Counter(re.match(r"[A-Z]+", x["id"]).group() for x in QUESTIONS)))

    data = {"_meta": {
        "status": "NACRT (DRAFT) — pitanja, stranice i očekivane odgovore treba RUČNO provjeriti u PDF-u prije upotrebe",
        "created": "2026-12-05", "generator": "scripts/build_eval_v2_draft.py",
        "groups": {"K16-K30": "kurikulumi", "M05-M10": "multi-hop (2 fajla)",
                   "E04-E15": "izvorno engleska pitanja o pravilnicima (question_en je original)",
                   "KU05-KU14": "bez odgovora (regex dokaz odsustva u generatoru)",
                   "F01-F10": "follow-up; polje history = prethodni par user/assistant; ostala polja se odnose na follow-up"},
        "source_page": "1-based stranica PDF-a (None = više izvora / HTML)",
        "note": "relevant_contains su provjereni automatski nad indeksom kb_v2; answer_keyphrases su prijedlog na "
                "bosanskom, answer_keyphrases_en engleski ekvivalenti (brojevi/šifre identični). "
                "history_relevant_* služe samo za provjeru utemeljenosti prvog pitanja u F parovima."},
        "questions": QUESTIONS}
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n{len(QUESTIONS)} pitanja → {OUT}" + ("  (SVE PROVJERE PROŠLE)" if ok else "  (neke provjere NISU prošle — popraviti!)"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

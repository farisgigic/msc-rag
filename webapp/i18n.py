"""
Interface language (bs | en), chosen by the student with the switch in the top bar.

The Bosnian text in the templates is the source; EN maps it to English. Missing entries fall back to
Bosnian. Only the interface is translated: the student asks the chatbot in whichever language they want,
and answers, scenario tasks and example questions are not touched.
"""

from fastapi import Request

LANGS = ("bs", "en")
DEFAULT_LANG = "bs"
LANG_COOKIE = "lang"


def get_lang(request: Request | None) -> str:
    lang = request.cookies.get(LANG_COOKIE) if request is not None else None
    return lang if lang in LANGS else DEFAULT_LANG


def translate(text: str, lang: str) -> str:
    return EN.get(text, text) if lang == "en" else text


def gettext(request: Request | None):
    lang = get_lang(request)
    return lambda text: translate(text, lang)


EN = {
    # ── base.html ──
    "istraživački prototip": "research prototype",
    "Preskoči na sadržaj": "Skip to content",
    "Glavna navigacija": "Main navigation",
    "Administracija": "Administration",
    "Test chat": "Test chat",
    "Početna": "Home",
    "Chat": "Chat",
    "Odjava": "Sign out",
    "Privatnost": "Privacy",
    "Jezik": "Language",
    "Razvojno okruženje": "Development environment",
    "tekst saglasnosti još nije odobren": "consent text not yet approved",
    "Istraživački prototip (magistarski rad, IBU) — nije zvanični IBU servis. Za službene informacije javi se Studentskoj službi.":
        "Research prototype (master's thesis, IBU) — not an official IBU service. For official information, contact Student Services.",

    # ── landing.html ──
    "Za IBU studente": "For IBU students",
    "Pitaj sve o studiranju na IBU": "Ask anything about studying at IBU",
    "Ispiti, stipendije, biblioteka, predmeti po semestrima — asistent odgovara iz zvaničnih IBU dokumenata.":
        "Exams, scholarships, the library, courses by semester — the assistant answers from official IBU documents.",
    "Niste dali saglasnost, pa niste uključeni u istraživanje. Hvala na interesu.":
        "You did not give consent, so you are not included in the study. Thank you for your interest.",
    "Nastavi": "Continue",
    "Prijava studentskim Google računom": "Sign in with your student Google account",
    "Samo @{domain} računi.": "Only @{domain} accounts.",
    "Tri koraka": "Three steps",
    "Prijavi se": "Sign in",
    "Studentskim Google računom.": "With your student Google account.",
    "Pitaj": "Ask",
    "Svojim riječima, kao da pitaš kolegu.": "In your own words, as if asking a classmate.",
    "Ocijeni": "Rate",
    "Reci nam da li je odgovor pomogao.": "Tell us whether the answer helped.",
    "Pravila studiranja": "Study regulations",
    "na bosanskom": "in Bosnian",
    "Predmeti i semestri": "Courses and semesters",
    "na engleskom": "in English",
    "Podaci se čuvaju pod pseudonimom.": "Data is stored under a pseudonym.",
    "Detalji": "Details",

    # ── consent.html / privacy.html / withdrawn.html ──
    "Saglasnost": "Consent",
    "Prijavljeni ste kao": "You are signed in as",
    "Pročitao/la sam i pristajem da učestvujem": "I have read this and agree to take part",
    "Ne pristajem": "I do not agree",
    "Privatnost i istraživanje": "Privacy and the study",
    "Povlačenje": "Withdrawal",
    "Povukli ste se iz istraživanja": "You have withdrawn from the study",
    "Vaši podaci neće biti korišteni u analizi. Ako ste se predomislili, prijavite se ponovo i dajte saglasnost. Za pitanja kontaktirajte istraživača.":
        "Your data will not be used in the analysis. If you change your mind, sign in again and give consent. "
        "For questions, contact the researcher.",

    # ── dashboard.html ──
    "Zdravo": "Hi",
    "Hvala! Upitnik je sačuvan.": "Thank you! The questionnaire has been saved.",
    "Vaše učešće": "Your participation",
    "bodova": "points",
    "scenarija": "scenarios",
    "pitanja": "questions",
    "ocjena": "ratings",
    "Scenariji": "Scenarios",
    "{a} od {b}": "{a} of {b}",
    "Scenarij": "Scenario",
    "✓ Završen": "✓ Completed",
    "Nije završen": "Not completed",
    "Nema dodijeljenih scenarija.": "No scenarios assigned.",
    "Tvoj zadatak": "Your task",
    "Postavi pitanje asistentu": "Ask the assistant a question",
    "Ocijeni {n} odgovora": "Rate {n} answers",
    "Popuni kratki upitnik": "Fill in a short questionnaire",
    "Otvori chat": "Open chat",
    "✓ Upitnik popunjen": "✓ Questionnaire completed",
    "Završni upitnik": "Final questionnaire",
    "Povlačenje iz istraživanja": "Withdraw from the study",
    "Nakon povlačenja više nećete moći koristiti asistenta, a vaši podaci biće izuzeti iz analize.":
        "After withdrawing you will no longer be able to use the assistant, and your data will be excluded from the analysis.",
    "Povlačim se iz istraživanja": "I withdraw from the study",

    # ── chat.html / chat.js ──
    "Napišite pitanje svojim riječima. Scenarij je završen kad ocijenite odgovor.":
        "Write the question in your own words. The scenario is complete once you rate the answer.",
    "Završen": "Completed",
    "Kako pitati": "How to ask",
    "Pravila, ispiti, stipendije": "Regulations, exams, scholarships",
    "→ na bosanskom": "→ in Bosnian",
    "→ na engleskom, puni naziv programa": "→ in English, with the full programme name",
    "Jedno pitanje, punom rečenicom": "One question, as a full sentence",
    "Probaj": "Try",
    "Ne upisuj lične podatke.": "Do not enter personal data.",
    "← Početna": "← Home",
    "Razgovor": "Conversation",
    "Zdravo! Pitaj me nešto o studiranju na IBU ili klikni na jedan od primjera. Nakon odgovora ga ocijeni. 🙂":
        "Hi! Ask me something about studying at IBU or click one of the examples. Rate the answer afterwards. 🙂",
    "Vaše pitanje": "Your question",
    "Napiši pitanje…": "Write a question…",
    "Pošalji": "Send",
    "Ocijeni odgovor": "Rate the answer",
    "Da li si dobio/la odgovor na svoje pitanje?": "Did you get an answer to your question?",
    "Da": "Yes",
    "Djelimično": "Partly",
    "Ne": "No",
    "Da li je odgovor tačan?": "Is the answer correct?",
    "Ne znam": "I don't know",
    "Šta nije u redu?": "What is wrong?",
    "(može više)": "(select all that apply)",
    "Pogrešna informacija": "Wrong information",
    "Nepotpun odgovor": "Incomplete answer",
    "Odgovor na drugu temu": "Answers a different topic",
    "Kaže da ne zna, a informacija postoji": "Says it doesn't know, but the information exists",
    "Nejasno napisano": "Unclearly written",
    "Da nema asistenta, gdje bi potražio/la ovaj odgovor?": "Without the assistant, where would you look for this answer?",
    "Studentska služba": "Student Services",
    "Profesor": "Professor",
    "Web stranica / pravilnik": "Website / regulations",
    "Kolega": "Classmate",
    "Ne bih tražio/la": "I wouldn't look",
    "Dodaj komentar": "Add a comment",
    "Komentar": "Comment",
    "Pošalji ocjenu": "Submit rating",
    "Greška": "Error",
    "Hvala na ocjeni!": "Thanks for rating!",
    "Scenarij završen.": "Scenario completed.",
    "Tražim odgovor u dokumentima": "Searching the documents",
    "Još radim — ponekad odgovor potraje do 20 sekundi.": "Still working — an answer can sometimes take up to 20 seconds.",
    "Izvori": "Sources",

    # ── questionnaire.html / questionnaire.py ──
    "Upitnik ste već popunili. Hvala!": "You have already completed the questionnaire. Thank you!",
    "Nazad na početnu": "Back to home",
    "Oko 5 minuta. Sva pitanja su obavezna osim komentara.": "About 5 minutes. All questions are required except the comment.",
    "1. O tebi": "1. About you",
    "2. Korištenje asistenta": "2. Using the assistant",
    "1 = uopšte se ne slažem, 5 = potpuno se slažem.": "1 = strongly disagree, 5 = strongly agree.",
    "3. Ukupno": "3. Overall",
    "Koliko si ukupno zadovoljan/na asistentom? (1–5)": "Overall, how satisfied are you with the assistant? (1–5)",
    "Komentar (neobavezno)": "Comment (optional)",
    "Pošalji upitnik": "Submit questionnaire",
    # SUS items: the original English wording (Brooke 1996)
    "Mislim da bih ovaj sistem rado koristio/la često.": "I think that I would like to use this system frequently.",
    "Sistem mi se čini nepotrebno složenim.": "I found the system unnecessarily complex.",
    "Sistem je jednostavan za korištenje.": "I thought the system was easy to use.",
    "Mislim da bi mi bila potrebna pomoć stručne osobe da bih mogao/la koristiti ovaj sistem.":
        "I think that I would need the support of a technical person to be able to use this system.",
    "Različite funkcije ovog sistema su dobro povezane.": "I found the various functions in this system were well integrated.",
    "Mislim da u sistemu ima previše nedosljednosti.": "I thought there was too much inconsistency in this system.",
    "Pretpostavljam da bi većina ljudi vrlo brzo naučila koristiti ovaj sistem.":
        "I would imagine that most people would learn to use this system very quickly.",
    "Sistem mi je bio vrlo nespretan za korištenje.": "I found the system very cumbersome to use.",
    "Osjećao/la sam se vrlo sigurno dok sam koristio/la sistem.": "I felt very confident using the system.",
    "Morao/la sam naučiti mnogo stvari prije nego što sam mogao/la koristiti ovaj sistem.":
        "I needed to learn a lot of things before I could get going with this system.",
    "Na kojem si ciklusu studija?": "Which study cycle are you in?",
    "Bachelor": "Bachelor",
    "Master": "Master",
    "Doktorski": "Doctoral",
    "Koliko često se obraćaš Studentskoj službi?": "How often do you contact Student Services?",
    "Nikad": "Never",
    "1–2 puta po semestru": "1–2 times per semester",
    "Češće": "More often",
    "Koliko obično čekaš odgovor Studentske službe?": "How long do you usually wait for a reply from Student Services?",
    "Isti dan": "Same day",
    "1–2 dana": "1–2 days",
    "3 ili više dana": "3 or more days",
    "Ne znam / nisam pisao/la": "I don't know / I haven't written to them",
    "Na kojem jeziku ti je lakše postavljati pitanja?": "In which language is it easier for you to ask questions?",
    "Bosanski": "Bosnian",
    "Engleski": "English",
    "Isto mi je": "No preference",
    "Bi li koristio/la ovakvog asistenta umjesto pisanja Studentskoj službi?":
        "Would you use an assistant like this instead of writing to Student Services?",
    "Nisam siguran/na": "Not sure",
    "Vjerujem odgovorima asistenta.": "I trust the assistant's answers.",
    "Odgovorite na tvrdnju {i}.": "Please answer statement {i}.",
    "Odaberite ukupno zadovoljstvo (1–5).": "Please select your overall satisfaction (1–5).",
    "Odaberite koliko vjerujete odgovorima (1–5).": "Please select how much you trust the answers (1–5).",
    "Odgovorite na pitanje: {q}": "Please answer the question: {q}",

    # ── error pages and server messages shown to students ──
    "Nešto nije u redu": "Something went wrong",
    "Stranica nije pronađena.": "Page not found.",
    "Prijava nije uspjela": "Sign-in failed",
    "Pokušaj ponovo": "Try again",
    "Prijava nije uspjela.": "Sign-in failed.",
    "Učešće je moguće samo sa studentskim IBU računom (@stu.ibu.edu.ba). Odjavite se iz ličnog Google računa i prijavite se studentskim.":
        "You can only take part with a student IBU account (@stu.ibu.edu.ba). Sign out of your personal Google account "
        "and sign in with your student account.",
    "Ovaj račun nije IBU studentski Google račun. Prijavite se sa adresom @stu.ibu.edu.ba.":
        "This is not an IBU student Google account. Sign in with your @stu.ibu.edu.ba address.",
    "Google nije potvrdio vašu email adresu. Pokušajte ponovo sa studentskim računom.":
        "Google has not verified your email address. Try again with your student account.",
    "Google nije poslao email adresu. Pokušajte ponovo.": "Google did not send an email address. Please try again.",
    "Vaš pristup je onemogućen. Kontaktirajte istraživača.": "Your access has been disabled. Contact the researcher.",
    "Prijava nije uspjela ili je prekinuta. Pokušajte ponovo.": "Sign-in failed or was interrupted. Please try again.",
    "Google prijava nije konfigurisana.": "Google sign-in is not configured.",
    "Niste prijavljeni.": "You are not signed in.",
    "Potrebna je saglasnost za učešće.": "Consent is required to take part.",
    "Neispravan sigurnosni token. Osvježite stranicu.": "Invalid security token. Please refresh the page.",
    "Chatbot trenutno nije dostupan.": "The chatbot is currently unavailable.",
    "Sačekajte nekoliko sekundi prije sljedećeg pitanja.": "Please wait a few seconds before the next question.",
    "Dostigli ste dnevni broj pitanja. Hvala! Nastavite sutra.":
        "You have reached the daily number of questions. Thank you! Continue tomorrow.",
    "Testiranje je za danas pauzirano (dostignut dnevni limit). Pokušajte sutra.":
        "Testing is paused for today (daily limit reached). Please try tomorrow.",
    "Pitanje je prazno.": "The question is empty.",
    "Pitanje može imati najviše {n} znakova.": "A question can have at most {n} characters.",
    "Scenarij nije pronađen.": "Scenario not found.",
    "Odgovor nije pronađen.": "Answer not found.",
    "Ovaj odgovor ste već ocijenili.": "You have already rated this answer.",
    "Upitnik još nije otključan.": "The questionnaire is not unlocked yet.",
}

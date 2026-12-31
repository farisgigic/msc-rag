"""
Final questionnaire: System Usability Scale (SUS, Brooke 1996) + overall satisfaction
+ v1 research items (participant profile, support baseline, trust, language preference).

DRAFT: the Bosnian wording of the SUS items is a working translation and must be reviewed
(ideally against a published, validated translation) before the pilot. Changing the wording
requires a new QUESTIONNAIRE_VERSION.
"""

QUESTIONNAIRE_VERSION = "sus-bs-draft-v1"

SUS_ITEMS = [
    "Mislim da bih ovaj sistem rado koristio/la često.",
    "Sistem mi se čini nepotrebno složenim.",
    "Sistem je jednostavan za korištenje.",
    "Mislim da bi mi bila potrebna pomoć stručne osobe da bih mogao/la koristiti ovaj sistem.",
    "Različite funkcije ovog sistema su dobro povezane.",
    "Mislim da u sistemu ima previše nedosljednosti.",
    "Pretpostavljam da bi većina ljudi vrlo brzo naučila koristiti ovaj sistem.",
    "Sistem mi je bio vrlo nespretan za korištenje.",
    "Osjećao/la sam se vrlo sigurno dok sam koristio/la sistem.",
    "Morao/la sam naučiti mnogo stvari prije nego što sam mogao/la koristiti ovaj sistem.",
]


# Single-choice research items: (field, question, [(value, label)], what it serves in the thesis)
CHOICE_ITEMS = [
    ("study_cycle", "Na kojem si ciklusu studija?",
     [("bachelor", "Bachelor"), ("master", "Master"), ("phd", "Doktorski")], "segmentation"),
    ("ss_frequency", "Koliko često se obraćaš Studentskoj službi?",
     [("never", "Nikad"), ("1_2_semester", "1–2 puta po semestru"), ("more", "Češće")], "efficiency baseline"),
    ("ss_wait", "Koliko obično čekaš odgovor Studentske službe?",
     [("same_day", "Isti dan"), ("1_2_days", "1–2 dana"), ("3plus_days", "3 ili više dana"),
      ("unknown", "Ne znam / nisam pisao/la")], "efficiency baseline"),
    ("preferred_lang", "Na kojem jeziku ti je lakše postavljati pitanja?",
     [("bs", "Bosanski"), ("en", "Engleski"), ("same", "Isto mi je")], "RQ3 moderator"),
    ("would_use", "Bi li koristio/la ovakvog asistenta umjesto pisanja Studentskoj službi?",
     [("yes", "Da"), ("unsure", "Nisam siguran/na"), ("no", "Ne")], "support deflection"),
]
TRUST_ITEM = "Vjerujem odgovorima asistenta."  # 1–5, RQ2 (refusals / uncertain answers)


def sus_score(values: list[int]) -> float:
    """Standard SUS scoring: odd items (v-1), even items (5-v), sum × 2.5 → 0–100."""
    total = sum((v - 1) if i % 2 == 0 else (5 - v) for i, v in enumerate(values))
    return total * 2.5


def parse_answers(form, tr=lambda text: text) -> tuple[dict, list[str]]:
    """`tr` translates the error messages into the interface language."""
    errors, sus = [], []
    for i in range(1, len(SUS_ITEMS) + 1):
        raw = form.get(f"sus{i}")
        if raw not in {"1", "2", "3", "4", "5"}:
            errors.append(tr("Odgovorite na tvrdnju {i}.").format(i=i))
        else:
            sus.append(int(raw))
    satisfaction = form.get("satisfaction")
    if satisfaction not in {"1", "2", "3", "4", "5"}:
        errors.append(tr("Odaberite ukupno zadovoljstvo (1–5)."))
    trust = form.get("trust")
    if trust not in {"1", "2", "3", "4", "5"}:
        errors.append(tr("Odaberite koliko vjerujete odgovorima (1–5)."))
    choices = {}
    for field, question, options, _ in CHOICE_ITEMS:
        value = form.get(field)
        if value not in {v for v, _ in options}:
            errors.append(tr("Odgovorite na pitanje: {q}").format(q=tr(question)))
        choices[field] = value
    comment = (form.get("comment") or "").strip()[:2000]
    if errors:
        return {}, errors
    return {
        "sus": sus,
        "sus_score": sus_score(sus),
        "satisfaction": int(satisfaction),
        "trust": int(trust),
        **choices,
        "comment": comment or None,
    }, []

# Kako radi RAG sistem — objašnjenje za početnike

Ovaj dokument objašnjava, korak po korak i bez predznanja, kako IBU asistent pronalazi odgovore: šta su **chunkovi**, šta je **tokenizacija**, kako radi **pretraga** i šta se tačno **šalje modelu**. Primjeri su stvarni, izvučeni iz našeg sistema. Pregled cijele aplikacije je u [`O_APLIKACIJI.md`](O_APLIKACIJI.md).

---

## 1. Ideja u jednoj rečenici

> **RAG (Retrieval-Augmented Generation)** = prvo **pronađi** (*retrieval*) nekoliko relevantnih odlomaka iz dokumenata, pa onda neka jezički model **napiše odgovor** (*generation*) samo na osnovu tih odlomaka.

**Analogija: ispit „otvorene knjige“.** Student (jezički model) je pametan i dobro piše, ali ne zna napamet pravilnike IBU-a. Zato mu prije svakog pitanja bibliotekar (pretraga) pronađe i stavi na sto **5 kopiranih odlomaka** iz pravilnika. Student smije odgovoriti *samo* iz tih odlomaka. Ako odgovor nije u njima, mora reći „nemam tu informaciju“.

Iz toga slijede dvije važne stvari:
- odgovor je dobar samo onoliko koliko je bibliotekar donio prave odlomke. Kad pretraga promaši, ni najbolji model ne može pomoći (to je glavni nalaz rada);
- model ne smije izmišljati, i to mu se izričito kaže u uputstvu (promptu).

```
 PRIPREMA (jednom)                         SVAKO PITANJE (svaki put)
 ─────────────────                         ─────────────────────────
 PDF dokumenti                             pitanje studenta
     │ izvuci tekst                             │ 1. ispravi greške u kucanju
     ▼                                          ▼
 isjeci na chunkove ──► vektori (ChromaDB)  2. pretraži: vektori + riječi (BM25)
                   └──► riječi (BM25)           │ uzmi 5 najboljih chunkova
                                                ▼
                                           3. složi prompt: uputstvo + 5 chunkova + pitanje
                                                ▼
                                           4. Gemini napiše odgovor
                                                ▼
                                           5. odgovor + izvori studentu
```

---

## 2. Priprema: od PDF-a do baze znanja

Ovaj dio radi skripta `chatbot/ingest.py`, jednom, i ponovo svaki put kad se dodaju dokumenti.

### 2.1 Izvlačenje teksta

Svaki PDF iz `chatbot/data/pravilnici/` čita se **stranicu po stranicu**. Svaka stranica postaje komad teksta s oznakom odakle je (naziv fajla i broj stranice). Zato asistent kasnije može napisati izvor, npr. „Pravila studiranja za prvi ciklus, str. 6“.

> Izvlačenje teksta iz PDF-a nije savršeno. U našem primjeru riječ „trajanju“ je izašla kao „tra janju“. Takve sitnice mogu otežati pretragu.

### 2.2 Chunkovi: sječenje teksta na komade

**Zašto sječemo?** Model ne može (i ne treba) dobiti cijele pravilnike uz svako pitanje: to bi bilo sporo i skupo, a važna rečenica bi se izgubila u moru teksta. Zato tekst sječemo na male komade, **chunkove**, i modelu šaljemo samo nekoliko najrelevantnijih.

**Kako sječemo (postavka u pilotu, „Naive RAG“):**
- jedan chunk ima najviše **800 znakova** (otprilike jedan duži pasus);
- susjedni chunkovi se **preklapaju 150 znakova**, da rečenica na granici ne bude prepolovljena i izgubljena;
- sječe se „pametno“: prvo na prazne redove (pasuse), pa na redove, pa na rečenice (`. `), i tek ako ništa od toga ne pomogne, usred riječi.

Primjer stvarnog chunka (Pravila studiranja za prvi ciklus, 6. stranica, 710 znakova):

```
(5) Nastava se odvija u časovima u tra janju od 45 minuta. Između dva časa nastave
predviđena je pauza u trajanju od 15 minuta. (6) Nastava na svim odsjecima Univerziteta,
osim Odsjeka za orijentalnu filologiju, izvodi se na engleskom jeziku i/ili ...
```

Trenutna baza ima **10.337 chunkova** iz 44 PDF-a i 123 sažetka kurikuluma.

**Druga strategija iz rada (Parent-Document):** za pretragu se koriste još manji chunkovi (400 znakova, precizniji), ali se modelu šalje veći „roditeljski“ komad od 2000 znakova u kojem se mali nalazi (više konteksta). U radu je ova strategija pretraživala malo bolje, ali šalje 2,5 puta više teksta. U pilotu je isključena.

**Veličina je kompromis:**

| Mali chunkovi | Veliki chunkovi |
|---|---|
| precizniji, jedan chunk = jedna tema | više konteksta oko odgovora |
| ali mogu odsjeći uslov ili izuzetak iz susjednog pasusa | ali „razvodnjen“ sadržaj se teže poklopi s pitanjem, a model dobija više nebitnog teksta |

### 2.3 Dva indeksa za pretragu

Svaki chunk se spremi na **dva načina**, jer kasnije tražimo na dva načina:

1. **Kao vektor (za pretragu po značenju)**: pogledajte odjeljak 3.2. Vektori se čuvaju u bazi **ChromaDB**.
2. **Kao lista riječi (za pretragu po riječima)**: pogledajte odjeljak 3.3. Čuva se u **BM25 indeksu**.

---

## 3. Tokenizacija: kako računar „čita“ tekst

Računar ne razumije slova i riječi direktno. Tekst se prvo isječe na sitne jedinice, **tokene**, i to se zove **tokenizacija**. Bitno je znati da **u našem sistemu postoje tri različite tokenizacije**, jer svaki dio sistema ima svoju:

| Gdje | Kako dijeli tekst | Primjer: „Koliko izostanaka je dozvoljeno?“ |
|---|---|---|
| **BM25** (pretraga po riječima) | samo po razmacima, mala slova, bez ikakve obrade | `koliko` · `izostanaka` · `je` · `dozvoljeno?` |
| **MiniLM** (vektori) | na dijelove riječi iz engleskog rječnika (WordPiece) | `ko ##lik ##o i ##zos ##tana ##ka je do ##z ##vo ##l ##je ##no ?` |
| **Gemini** (jezički model) | Googleov vlastiti tokenizer | broji ga Google; cijeli upit ima oko 1.100–1.700 tokena |

### 3.1 Šta ovo znači u praksi

- **BM25 ne zna da su „ispit“, „ispita“ i „ispitu“ ista riječ.** Za njega su to tri različite riječi. Ne zna ni da je „dozvoljeno?“ (s upitnikom) isto što i „dozvoljeno“. Bosanski ima mnogo padeža, pa to smanjuje broj pogodaka.
- **MiniLM je treniran na engleskom.** Engleske riječi ostaju cijele (`how many absence ##s are allowed`), a bosanske se raspadnu na sitne, besmislene komadiće (`i ##zos ##tana ##ka`). Model zato slabije „razumije“ bosanski tekst. Usput briše kvačice: „školarina“ postaje `sk ##olar ##ina`.
- **MiniLM čita najviše 256 tokena po chunku.** Ostatak se odsiječe. Kod naših chunkova to se dešava u oko 6% slučajeva; medijan je 122 tokena.
- **Gemini tokeni su bitni za brzinu i cijenu.** Što je upit duži (5 chunkova + uputstvo + pitanje), to je više tokena, a time je odgovor sporiji i skuplji. Jedno pitanje košta otprilike 0,1–0,2 centa.

### 3.2 Vektor: značenje pretvoreno u brojeve

**Embedding model** (`all-MiniLM-L6-v2`) pretvara tekst u **vektor**, tj. listu od **384 broja**. Na primjer, rečenica „Koliko traje jedan čas?“ postaje:

```
[0.009, 0.087, -0.056, -0.017, -0.109, ... još 379 brojeva]
```

Pojedinačni brojevi ništa ne znače čovjeku. Važno je da **tekstovi sličnog značenja dobiju slične vektore**, tj. da su „blizu“ jedan drugom u prostoru od 384 dimenzije. Zato vektorska pretraga može spojiti „koliko puta smijem izostati“ i „dozvoljeni broj izostanaka“, iako nemaju iste riječi.

Analogija: zamislite mapu na kojoj je svaki chunk tačka. Chunkovi o ispitima su u jednom kraju mape, o stipendijama u drugom. Pitanje se također pretvori u tačku, a pretraga traži najbliže tačke.

### 3.3 BM25: pretraga po zajedničkim riječima

BM25 je klasična formula iz pretraživača. Za svaki chunk računa skor na osnovu tri stvari:
1. **koliko riječi iz pitanja se pojavljuje u chunku**;
2. **koliko su te riječi rijetke** u cijeloj bazi. Rijetka riječ („Erasmus“, „popravni“) vrijedi mnogo, a česta („je“, „u“, „studij“) vrijedi malo;
3. **dužine chunka**: kraći chunk s istom riječju dobija nešto veći skor.

BM25 je odličan za **tačne pojmove**: šifre predmeta, nazive, „ECTS“, „Erasmus“. Ali ne zna sinonime i ne razumije značenje.

---

## 4. Pretraga: kako se biraju chunkovi koji idu modelu

Ovo radi funkcija `hybrid_search` u `chatbot/rag_engine.py`, za svako pitanje.

### Korak 0. Ispravka grešaka u kucanju

Prije pretrage, riječi iz pitanja koje ne postoje u dokumentima zamijene se najsličnijom riječju iz dokumenata (biblioteka RapidFuzz), npr. „sluzba“ → „služba“. Ponekad pogriješi („parking“ → „marking“), ali sve izmjene se bilježe.

### Korak 1. Dvije pretrage

- **Vektorska:** pitanje se pretvori u vektor, a ChromaDB vrati **20 najbližih chunkova**, svaki s *vektorskim skorom* između 0 i 1.
- **BM25:** svaki chunk u bazi dobije *BM25 skor*. Ti skorovi se preračunaju na raspon 0–1: najbolji chunk dobija 1, najslabiji 0.

### Korak 2. Spajanje skorova (hibrid)

Za svaki chunk:

```
konačni skor = α × vektorski skor + (1 − α) × BM25 skor        (u pilotu α = 0,5)
```

Ilustrativan primjer (izmišljeni brojevi, samo da se vidi računanje) za pitanje „Koliko traje jedan čas?“:

| Chunk | Vektorski | BM25 | Konačni (α = 0,5) |
|---|---|---|---|
| A: „Nastava se odvija u časovima od 45 minuta…“ | 0,62 | 0,90 | **0,76** |
| B: „Akademska godina počinje…“ | 0,55 | 0,30 | 0,43 |
| C: tekst koji vektorska pretraga nije vratila | 0 | 0,40 | 0,20 |

- **α = 1** znači samo vektorska pretraga, **α = 0** samo BM25. Rad je pokazao da sama vektorska pretraga radi najgore na bosanskim dokumentima (MiniLM ne zna dobro bosanski), a da je **kombinacija s BM25 ključna**.
- Primjer C pokazuje slabu tačku: chunk koji nije među 20 vektorskih dobija vektorski skor 0, pa mu je konačni skor najviše 0,5. Zato tabele (kodovi i brojevi) teško prolaze, i zato pravimo sažetke kurikuluma.

### Korak 3. Prag i izbor

- Chunkovi s konačnim skorom ispod **0,3** se odbacuju. U praksi ovo skoro nikad ne odbaci ništa, jer najbolji BM25 chunk uvijek dobije 1.
- Ostali se poredaju po skoru, i **5 najboljih** ide dalje (`top_k = 5`).

---

## 5. Šta se šalje modelu (prompt)

Model dobija dvije poruke:

**1. Sistemska poruka (pravila ponašanja)**, ukratko:

```
Ti si AI asistent Internacionalnog Burch Univerziteta (IBU)…
PRAVILA:
1. Odgovaraj ISKLJUČIVO na osnovu priloženog konteksta.
2. Ako odgovor nije u kontekstu, reci: "Nažalost, nemam tu informaciju u bazi. Molim kontaktirajte studentsku službu…"
3. Nikad ne izmišljaj datume, iznose, kontakte ili procedure koje nisu u kontekstu.
4. Odgovaraj na istom jeziku na kojem je postavljeno pitanje.
…
```

**2. Korisnička poruka: 5 chunkova + pitanje**, ovim redom:

```
Kontekst:
[1. Izvor: …/Pravila studiranja za prvi ciklus.pdf | Kategorija: ]
(5) Nastava se odvija u časovima u trajanju od 45 minuta. Između dva časa …

---

[2. Izvor: …]
…

---

[5. Izvor: …]
…

Pitanje studenta: Koliko traje jedan čas na bachelor studiju?
```

Zatim **Gemini 3.8 Flash** pročita sve to i napiše odgovor. Postavke:
- `temperature 0,2`, tj. malo „kreativnosti“, odgovori su stabilni;
- najviše 1.024 tokena odgovora;
- ako Google ne odgovori za 90 sekundi, odustaje se.

Primjer: „Čas traje 45 minuta, a između dva časa je pauza od 15 minuta.“

### Ako odgovora nema

- Ako model odgovori fiksnom porukom „Nažalost, nemam tu informaciju…“, to je **odbijanje**. Bolje je odbiti nego izmisliti.
- U pilotu je uključen i **drugi pokušaj**. Ako su pronađeni *srodni* chunkovi, model dobija drugo uputstvo: „napravi procjenu samo iz ovih odlomaka, navedi izvor i reci zašto nije sigurno“. Student takav odgovor vidi s oznakom **⚠️ Nesiguran odgovor (procjena)**. Ako ništa nije povezano, odbijanje ostaje.

---

## 6. Cijeli put jednog pitanja: primjer

```
Student: "Koliko traje jedan čas na bachelor studiju?"
  │
  ├─ ispravka kucanja:  nema izmjena
  ├─ BM25 riječi:       koliko · traje · jedan · čas · na · bachelor · studiju?
  ├─ MiniLM vektor:     [0.009, 0.087, -0.056, …] (384 broja)
  ├─ hibridna pretraga: 20 vektorskih kandidata + BM25 skorovi → spoji (α = 0,5) → 5 najboljih
  │                     #1 = "Pravila studiranja za prvi ciklus", str. 6 ("…od 45 minuta… pauza … 15 minuta")
  ├─ prompt:            pravila + 5 chunkova + pitanje  ≈ 1.100–1.700 Gemini tokena
  ├─ Gemini:            "Čas traje 45 minuta, a između dva časa je pauza od 15 minuta."
  └─ student vidi:      odgovor + "Izvori: Pravila studiranja za prvi ciklus, str. 6" + formu za ocjenu
```

Za istraživanje se bilježe: koji chunkovi su pronađeni i kojim redom, koliko je trajala pretraga, a koliko pisanje odgovora, koliko tokena je potrošeno, da li je odgovor odbijen ili procjena, i kako ga je student ocijenio.

---

## 7. Zašto asistent nekad griješi ili odbija

| Problem | Zašto se dešava | Šta bi pomoglo |
|---|---|---|
| Informacije nema u dokumentima | Asistent zna samo ono što je u bazi | Dodati dokumente (npr. cjenovnik) |
| Pretraga ne nađe pravi chunk | BM25 ne zna padeže; MiniLM slabo zna bosanski | Višejezični embedding model (npr. BGE-M3), re-ranking |
| Pitanje na engleskom o bosanskom pravilniku | Riječi se ne poklapaju, a MiniLM ne povezuje jezike | Pitati na jeziku dokumenta, prevoditi pitanje, višejezični model |
| Pogrešan ciklus ili odsjek | Pravila za tri ciklusa i kurikulumi su vrlo slični | Filtrirati po ciklusu ili odsjeku |
| Tabele (predmeti, ECTS) | Kodovi i brojevi nemaju „značenje“ za vektore | Sažeci tabela, što je već urađeno za kurikulume |

Najvažnija lekcija iz rada: **kad model dobije pravi chunk, gotovo uvijek odgovori tačno.** Kvalitet sistema zato prvenstveno zavisi od pretrage, a ne od modela.

---

## 8. Mali rječnik

| Pojam | Značenje |
|---|---|
| **RAG** | Pronađi odlomke, pa neka model odgovori samo iz njih |
| **Chunk** | Komad dokumenta (kod nas do 800 znakova) koji se pretražuje i šalje modelu |
| **Preklapanje (overlap)** | Zajednički tekst susjednih chunkova (150 znakova), da se rečenica ne izgubi |
| **Token** | Najmanja jedinica teksta s kojom model radi (riječ ili dio riječi) |
| **Tokenizacija** | Sječenje teksta na tokene; svaki model ima svoju |
| **Embedding / vektor** | Tekst pretvoren u listu brojeva (kod nas 384) koja opisuje značenje |
| **ChromaDB** | Baza koja čuva vektore i brzo nalazi najbliže |
| **BM25** | Formula koja boduje chunkove po zajedničkim (i rijetkim) riječima |
| **Hibridna pretraga** | Kombinacija vektorske pretrage i BM25 (težina α) |
| **top-k** | Koliko najboljih chunkova ide modelu (kod nas 5) |
| **Prompt** | Sve što model dobije: pravila + chunkovi + pitanje |
| **LLM** | Veliki jezički model koji piše odgovor (kod nas Gemini 3.8 Flash) |
| **Odbijanje** | Fiksni odgovor „nemam tu informaciju“ kad odgovora nema u chunkovima |
| **Halucinacija** | Kad model izmisli nešto čega nema u dokumentima; RAG i pravila u promptu služe da se to spriječi |

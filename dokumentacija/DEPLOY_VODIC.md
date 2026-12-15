# Vodič za deploy — IBU Study Assistant

Kratko uputstvo kako aplikaciju (`webapp/`) objaviti na internetu, da je studenti mogu testirati preko linka. Detalji o aplikaciji su u [`dokumentacija/O_APLIKACIJI.md`](dokumentacija/O_APLIKACIJI.md), a tehnički u [`webapp/README.md`](webapp/README.md).

---

## 1. Šta aplikaciji treba

- **RAM:** jedan proces troši oko **0,9 GB** (izmjereno sa svih 10.337 dijelova baze), pa je minimum server s **2 GB**, a preporuka **4 GB**.
- **Baza:** **PostgreSQL**, koji se dobija uz hosting ili radi na istom serveru.
- **Baza znanja:** indeksi su **upakovani u Docker sliku**. Kad promijenite dokumente, ponovo izgradite bazu i sliku (vidi 6).
- **HTTPS link:** potreban je zbog Google prijave.

## 2. Opcije i cijene (mjesečno, procjena na dan 27. 11. 2026)

| Opcija | Za koga | Procjena |
|---|---|---|
| **Hetzner Cloud CX23** (2 vCPU, 4 GB, EU) — **najjeftinije** | Ako vam ne smeta rad sa serverom preko terminala | **≈ €6** (+ PDV) |
| **Railway** (Hobby) — **najlakše** | Ako želite bez servera | **≈ $13–15** |
| DigitalOcean Droplet (2–4 GB) | Kao Hetzner, ali skuplje | ≈ $12–24 |
| Fly.io | Platforma u EU | ≈ €12–20 |
| Render (2 GB + PostgreSQL) | Lako, ali skupo | ≈ $44 |
| Hugging Face Spaces | **Ne preporučuje se**: javni kod, „spavanje“, nema trajne baze | $0 |

Na sve se dodaje **Gemini:** oko $0,0015–0,003 po pitanju, tj. **≈ $2–5 za 1.500 pitanja**. Opcionalno i domena, oko €10 godišnje.

Izvori: [Hetzner](https://www.hetzner.com/cloud/cost-optimized/), [Railway](https://railway.com/pricing), [DigitalOcean](https://www.digitalocean.com/pricing/droplets), [Fly.io](https://docs.fly.io/about/pricing), [Render](https://render.com/pricing).

---

## 3. Prije deploya (obavezno)

- [ ] **Mentor (i etička komisija, ako treba) je odobrio tekst saglasnosti.** Bez toga produkcija ne smije početi: aplikacija se namjerno neće pokrenuti dok nije `CONSENT_APPROVED=true`.
- [ ] **Google OAuth klijent** ([console.cloud.google.com/auth/clients](https://console.cloud.google.com/auth/clients)):
  - pod *Authorized redirect URIs* dodajte `https://<vaš-link>/auth/callback`;
  - pod *Audience* aplikacija mora biti **objavljena** (*In production*).
- [ ] **Produkcijski `.env`** (na serveru, ne commitovati). Razlike u odnosu na lokalni:

```env
APP_ENV=production
PUBLIC_BASE_URL=https://<vaš-link>
SESSION_SECRET=<novi nasumični niz>      # python3 -c "import secrets;print(secrets.token_urlsafe(48))"
DEV_LOGIN_ENABLED=false
CONSENT_APPROVED=true                    # tek nakon odobrenja
CONSENT_VERSION=v1                       # konačna verzija teksta
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
ADMIN_EMAILS=faris.gigic@stu.ibu.edu.ba
GEMINI_API_KEY=<isti ključ kao u chatbot/.env>
# samo za Hetzner/DigitalOcean (docker-compose):
SITE_DOMAIN=<vaš-link bez https://>
POSTGRES_PASSWORD=<jaka lozinka>
```

Ostale postavke (model, procjene, limiti) prepišite iz lokalnog `webapp/.env`.

---

## 4. Opcija A — Hetzner (najjeftinije, ~€6/mj)

1. **Server:** na [console.hetzner.com](https://console.hetzner.com) napravite projekt i server **CX23**:
   - lokacija Nürnberg, Falkenstein ili Helsinki;
   - image **Ubuntu 24.04**;
   - dodajte svoj SSH ključ.
2. **Adresa:**
   - ako imate domenu, napravite DNS **A** zapis `pilot.vasadomena.ba` → IP servera;
   - ako nemate, koristite besplatnu `<IP-sa-crticama>.sslip.io`, npr. `91-99-1-2.sslip.io`.
3. **Docker na serveru:**
   ```bash
   ssh root@<IP>
   curl -fsSL https://get.docker.com | sh
   ufw allow OpenSSH && ufw allow 80 && ufw allow 443 && ufw --force enable
   ```
4. **Kopirajte projekt sa laptopa** (iz foldera `magistarski/`):
   ```bash
   rsync -av --exclude 'venv' --exclude '__pycache__' --exclude '*.db*' --exclude 'chatbot/kb_backup_*' \
     --exclude 'documentation' --exclude 'ligoing' --exclude 'world_cup' --exclude '.env' \
     ./ root@<IP>:/opt/ibu/
   ```
5. **Na serveru napravite `/opt/ibu/webapp/.env`** po primjeru iz poglavlja 3 (`nano /opt/ibu/webapp/.env`).
6. **Pokrenite** (aplikacija, PostgreSQL i Caddy s automatskim HTTPS-om):
   ```bash
   cd /opt/ibu
   docker compose -f webapp/docker-compose.yml --env-file webapp/.env up -d --build
   ```
   Prvi build traje 5–10 minuta.
7. **Provjera:** `https://<vaš-link>/healthz` mora vratiti `{"ok":true,"chat":true}`.
8. **Backup:** uključite *Backups* za server (+20% cijene) ili povremeno pravite dump baze:
   ```bash
   docker compose -f webapp/docker-compose.yml exec db pg_dump -U pilot pilot > backup.sql
   ```

## 5. Opcija B — Railway (najlakše, ~$13–15/mj)

1. Napravite nalog na [railway.com](https://railway.com) i izaberite **Hobby** plan.
2. Napravite **New Project → Empty project**, pa **+ New → Database → PostgreSQL**.
3. Postavite aplikaciju:
   - instalirajte [Railway CLI](https://docs.railway.com/guides/cli);
   - u folderu `magistarski/` pokrenite `railway link` (izaberite projekt), pa `railway up`;
   - u postavkama servisa dodajte varijablu `RAILWAY_DOCKERFILE_PATH=webapp/Dockerfile`.
4. **Variables** servisa:
   - sve iz poglavlja 3, osim `SITE_DOMAIN` i `POSTGRES_PASSWORD`;
   - `DATABASE_URL=${{Postgres.DATABASE_URL}}`. Aplikacija sama prilagodi format adrese.
5. **Settings → Networking → Generate Domain:** to je vaš link (`….up.railway.app`). Upišite ga u `PUBLIC_BASE_URL` i u Google OAuth redirect URI.
6. **Provjera:** `https://<link>/healthz`.

Railway se može podesiti i iz ovog chata: povežite ga preko `/mcp` → Railway.

---

## 6. Ažuriranje (novi dokumenti ili kod)

Lokalno:

```bash
chatbot/venv/bin/python webapp/tools/curriculum_summaries.py     # ako ste mijenjali kurikulume
cd chatbot && PYTHONHASHSEED=0 venv/bin/python ingest.py && cd ..
```

Zatim:
- **Hetzner:** ponovite `rsync` (korak 4.4) i `docker compose … up -d --build` (korak 4.6);
- **Railway:** ponovo `railway up`.

Aplikacija sama prepozna novu bazu znanja i vodi je pod novim nazivom konfiguracije.

## 7. Nakon deploya

- [ ] Prijavite se svojim `@stu.ibu.edu.ba` računom: trebate završiti u administraciji.
- [ ] Probajte lični Gmail: mora biti odbijen.
- [ ] Postavite 2–3 pitanja i provjerite odgovor i izvore.
- [ ] Testirajte s 2–3 kolege, pa tek onda pošaljite link studentima.
- [ ] Potrošnju pratite u adminu („tokeni danas“) i na [aistudio.google.com/billing](https://aistudio.google.com/billing).

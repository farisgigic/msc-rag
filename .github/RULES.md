# Pravila za naslov PR-a

Naslov PR-a mora biti u formatu:

```
<emoji> <tip>(<scope>): <naziv PR-a>
```

Primjeri:

- `✨ feat(webapp1): admin lista studenata`
- `🐛 fix(chatbot): prazan odgovor kod reranka`
- `📝 docs(docs): uputstvo za deploy na Azure`

GitHub Action `PR title` čita ovaj fajl i provjerava naslov na svaki PR.
Da dodaš tip ili scope, dodaj red u tabelu ili listu ispod. Workflow ne treba mijenjati.

## Tipovi

Emoji mora odgovarati tipu.

| Emoji | Tip | Kada se koristi |
|-------|-----|-----------------|
| ✨ | `feat` | Nova funkcionalnost |
| 🐛 | `fix` | Ispravka greške |
| 📝 | `docs` | Samo dokumentacija |

## Scope

- `chatbot`
- `webapp1`
- `webapp`
- `docs`

## Naziv PR-a

Minimalna dužina: 5

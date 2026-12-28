# Onde Dói Clínica

**🇧🇷 [Português](README.md) · 🇺🇸 [English](README.en.md) · 🇪🇸 [Español](README.es.md)**

[![Onde Dói Clínica](guia/assets/banner-en.jpg)](https://inematds.github.io/onde-doi-clinica/guia/en/)

## What it is

A chat site and a dashboard that let a physiotherapist follow people who are in pain between one session and the next. The
person signs in with an e-mail address or phone number, says where it hurts in their own words, goes through a screening for
warning signs and receives animated exercises: the right way, the common mistake and what happens inside the body. Later they
come back and say how it went. The dashboard shows pain over the days, the alerts, the queue of questions and the whole
conversation. It does not diagnose. The system's screens are in Portuguese.

- **Demo (say what hurts, see the examples, no sign-up):** https://inematds.github.io/onde-doi-clinica/app/
- **Sample dashboard, with fictional people:** https://inematds.github.io/onde-doi-clinica/app/painel/
- **Guide:** https://inematds.github.io/onde-doi-clinica/guia/en/
- **Build from scratch:** [PLAYBOOK.en.md](PLAYBOOK.en.md) · **What is still missing:** [ROADMAP.en.md](ROADMAP.en.md) · **Where each exercise comes from:** [FONTES.md](FONTES.md) (in Portuguese)

GitHub Pages only shows static pages. Sign-up, saved conversations and the real dashboard run on your computer or server.

## Ask your AI

```
Read the repository https://github.com/inematds/onde-doi-clinica (the README, FONTES.md and ROADMAP.md). I am a
physiotherapist. Explain to me in plain language what the system does, what it does not do and what I need to check
before using it with a patient. Do not install or change anything before I say yes.
```

## How much it costs

The guide, the demo and the kit are free. Using it on your computer has no per-use charge. Creating new exercises uses the
Claude or ChatGPT subscription you already have. To open it to patients outside the clinic, you need a server: check the
price on the official website of whichever provider you hire.

- **🧠 AI:** optional. Creates an exercise (`./clinica gerar`) or a photo (`./clinica foto`). It uses up your plan's limit; API keys in the environment are removed before the AI is called.
- **⚙️ Program, no AI:** conversation, screening, animations and dashboard.
- **🔌 External service:** none is turned on by default. E-mail, Telegram and WhatsApp are optional, with your own accounts.

## What's in the kit

This kit helps you follow people who are in pain between one session and the next. For that, you get:

**The main pieces**

- **[Chat site](web/index.html)**: sign-up with e-mail or phone number, free conversation, screening and exercises.
- **[Physiotherapist's dashboard](web/painel.js)**: alerts, queue, pain progress, plan, notes and reply, with a password.
- **[Library of 20 exercises](biblioteca/exercicios.json)**: 8 body regions, with three animations, GIF, photo, steps, dose and source.
- **[Exercise creator](clinica_app/gerar.py)**: asks Claude Code or Codex for a new example and saves it as a draft.
- **[Connections to e-mail, Telegram and WhatsApp](clinica_app/canais.py)**: turned off by default.

**What comes with it**

- **[Demo](app/index.html)** and **[sample dashboard](app/painel/index.html)**: open in the browser, with no server.
- **[Fictional people](clinica_app/exemplo.py)**: fill the dashboard so you can get to know it.
- **[Sample draft made by AI](exemplos/rascunho-posterior-coxa.json)**: shows the format of an exercise.
- **[Sources](FONTES.md)** (in Portuguese), **[playbook](PLAYBOOK.en.md)**, **[next steps](ROADMAP.en.md)** and **[tests](tests)**.

## How it differs from the sister projects

| Project | Who it is for | How it works |
|---|---|---|
| [Onde Dói](https://github.com/inematds/onde-doi) | the person on their own | says where it hurts and sees the movement; nothing is stored |
| [Onde Dói DR](https://github.com/inematds/onde-doi-dr) | professional and patient, no server | the plan is sent by link and the patient sends back the report |
| [Atende Fisioterapia](https://github.com/inematds/atende-fisioterapia) | the clinic | scheduling, sessions, confirmations and prescribed exercises |
| **Onde Dói Clínica** | physiotherapist and patient, with a server | the conversation about the pain happens in the system and the record is automatic |

The catalogue and the drawing engine started in Onde Dói; the 4 exercises from NHS Royal Berkshire, the common mistake, the
inside view, the photos, the saved conversation and the dashboard are new.

---

## Technical installation

Requires Python 3.10 or newer, with no packages. Node 18 or newer only to create exercises and for one of the tests.
Tested on Linux, with Python 3.12 and Node 24, on 27/12/2026.

```bash
git clone https://github.com/inematds/onde-doi-clinica && cd onde-doi-clinica
python3 -m unittest discover -s tests   # 47 testes
./clinica senha                         # cria a senha do painel (10 letras ou mais)
./clinica exemplo                       # opcional: pessoas fictícias no painel
./clinica abrir                         # site em http://localhost:8090/ e painel em /painel
```

With Docker: `docker compose run --rm clinica python3 clinica senha` and then `docker compose up -d --build`. The port opens only on `127.0.0.1`.

| Command | What it does |
|---|---|
| `./clinica biblioteca` | lists the exercises and the status of each one |
| `./clinica gerar "alongar atrás da coxa" --regiao joelho [--motor codex]` | asks the AI for an example; it becomes a draft |
| `./clinica foto <id>` | creates the photo for a draft with Codex (Codex runs without folder protection; needs ffmpeg) |
| `./clinica email` | reads new e-mails once, with the channel turned on |
| `./clinica backup copia.db` | copies the database while the system is running (the `dados/biblioteca` folder is copied separately) |

| File | What it is for |
|---|---|
| `clinica_app/conversa.py` | the conversation: pain → screening → score → exercises → how it went |
| `clinica_app/regras.py` and `biblioteca/regras.json` | regions, warning signs and texts; the demo reads the same JSON through `app/regras.js` |
| `clinica_app/biblioteca.py` | the single gate: only an exercise with a source and approved (or from the seed set) gets out |
| `clinica_app/pessoas.py` | sign-up, return code, merging and deleting records |
| `clinica_app/contato.py` | isolated point for contact validation (phase 2) |
| `clinica_app/painel.py`, `servidor.py`, `base.py` | dashboard, HTTP and SQLite database |
| `desenho/motor.js`, `gerar.js`, `gif.js` | turn the poses into animated SVG and GIF |
| `dados/` | database and drafts; kept out of Git |

**Opening it to outside patients:** put an https proxy (Caddy or Nginx) in front of port 8090, set `PUBLIC_URL`
in `.env` and have the proxy limit requests per address: behind it, the internal limit sees everyone as a single one.
Do not open port 8090 directly to the internet.

**Turning on a channel:** copy `.env.exemplo` to `.env`, fill in the lines for the channel and restart. E-mail needs a scheduled
task that runs `./clinica email`; Telegram and WhatsApp arrive by webhook. All three were tested **only with local simulation**.

**Tests:** screening in every region and at any step, drafts blocked on all channels, history that does not open with the
contact alone, dashboard password, e-mail with photo and GIF, simulated Telegram and WhatsApp, and the demo reading the sentence the same way as the server.
In the browser: `node tests/navegador.mjs` (needs Playwright) goes through the whole path and shuts down the server at the end.

## The process, from start to finish

1. 🧠 Install, create the password and check the library on the dashboard, taking out of use whatever you do not want. `./clinica senha` · `./clinica abrir`
2. ⚙️ The person signs up at `/`, accepts the notice and keeps the code.
3. ⚙️ They describe the pain; the system does the screening. A warning sign pauses the exercises and goes to the top of the dashboard.
4. ⚙️ With no alert, it asks for the pain from 0 to 10 and sends two approved exercises.
5. ⚙️ The person comes back and says how it went; the score goes into the chart.
6. 🧠 The physiotherapist looks at `/painel`: resolves alerts, answers the queue, adjusts the plan.
7. 🤖 Missing an exercise: `./clinica gerar "…" --regiao …` → draft.
8. 🧠 Read the source, watch the animations and approve on the dashboard. Only then does it reach the patient.
9. ⚙️ Keep a copy: `./clinica backup copia.db`.

For those who work on the code: changed a pose → `node desenho/gerar.js` and `node desenho/gif.js`; changed a rule or example → `python3 ferramentas/exporta-exemplo.py`; then the tests, commit and push (Pages publishes by itself).

## Limits

- No physiotherapist has reviewed the library, and no real patient has used the system so far.
- The screening looks for known words. A sentence written another way may get through; that is why the list of signs is always shown.
- E-mail and phone number are not verified ([phase 2](ROADMAP.en.md)). Someone who types another person's contact does not see that person's conversation.
- The alert appears on the dashboard; nobody gets a notification on their phone.
- The database is not encrypted. Protect the computer and the backup copy.
- Your profession's rules on remote care and record keeping apply just the same.

MIT License.

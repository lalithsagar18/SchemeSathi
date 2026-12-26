# SchemeSathi

A voice-based finder for Indian government schemes. Ask in English, Hindi or Telugu, answer a
question or two, and see which schemes you likely qualify for, which papers to keep ready and how to apply.

**Live site: <https://scheme-sathi-ashen-tau.vercel.app>** (use Chrome to speak to it)

It is an independent guide, not a government service. It never asks for Aadhaar or bank numbers.

## Run it on your computer

You need Python 3.12 or newer. Nothing else to install, and no build step.

```powershell
python run.py
```

Then open <http://localhost:8765> in Chrome. On Windows you can double-click `start-schemesathi.bat` instead.

Run the tests with:

```powershell
python -m unittest
```

## How it works

```text
you speak or type  ->  browser (speech to text)  ->  POST /api/ask
                                                        |
                     understand.py picks out occupation, state, land, age, tax, ration card
                                                        |
                     rules.py checks every scheme's rules and picks the next question
                                                        |
                     results, amounts, papers and steps  ->  the screens
```

Fixed rules in `backend/rules.py` decide who qualifies. No AI model decides that.

| Folder | What is in it |
|---|---|
| `frontend/` | The website: plain HTML, CSS and JavaScript |
| `backend/` | The API, the eligibility rules, sentence understanding and `catalog.json` (14 schemes) |
| `api/` | The entry point Vercel uses |
| `tests/` | Rules, understanding, API and the optional Claude step |

## API

| Request | Body | Answer |
|---|---|---|
| `GET /api/health` | | `{ ok, understanding: "rules" or "claude", schemes, checked_on }` |
| `GET /api/schemes` | | Schemes, documents and states in three languages |
| `POST /api/ask` | `{ text, profile, pending, skipped }` | `{ profile, results, question, understood_by }` |
| `POST /api/match` | `{ profile, skipped }` | `{ profile, results, question }` |

```text
profile   { occupation, state, land_acres, age, pays_tax, bpl }   all optional
results   [{ id, status: "eligible" | "check" | "not", checks: [{ id, state, field }],
             value: { kind, amount } }]
question  the profile field to ask about next, or null
```

## Optional: better understanding with Claude

Without a key, sentences are read by pattern matching. If the server has an `ANTHROPIC_API_KEY`,
Claude (`claude-opus-5-6`) reads them instead, which copes better with free, mixed-language speech.
Claude only reports what you said about yourself; the rules still decide. If the call fails, is
refused or is too slow, the patterns answer.

- To turn it on, add `ANTHROPIC_API_KEY` to the server's environment (on Vercel: Project Settings,
  Environment Variables) and redeploy. On your own computer, also run `pip install -r requirements.txt`.
- Your sentence is then sent to Anthropic, with long numbers (Aadhaar, phone, account) removed first.
  This model needs 30-day data retention on your Anthropic organisation.
- Each call costs money. A server instance makes at most 30 a minute, which is not a total limit,
  so also set a spend limit in the Claude Console.

## Deploy

The live site runs on Vercel and is connected to this repository, so every push to `main` updates it.
To deploy a copy, import the repository in Vercel and press Deploy, with no settings to change.
`vercel.json` serves `frontend/` as the website and sends `/api/...` to `api/index.py`.

## Voice support

- Voice input needs an internet connection and works in Chrome, which sends the audio to Google's
  speech service. Edge has had reports of voice input failing.
- The browser only allows the microphone on `https://` sites and on `localhost`.
- Read-aloud uses the voices on the device. If there is no Hindi or Telugu voice, the app says so.

## Before anyone relies on it

- Scheme details were checked on 26 December 2026, mostly against government pages found through
  web search. Each scheme links its source.
- Rythu Bharosa and Annadata Sukhibhava could not be confirmed on an official page. The app labels them so.
- Each scheme's rules are simplified. Exclusions that are not asked about appear as notes.
- State schemes are covered only for Telangana and Andhra Pradesh.
- The passbook's amounts are estimates from those rules. Loans and insurance cover are listed
  separately and never added into the yearly figure.
- The Hindi and Telugu wording needs review by a native speaker.

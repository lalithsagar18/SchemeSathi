# SchemeSathi

A voice-based finder for Indian government schemes. Speak in English, Hindi, Telugu, Kannada, Tamil
or Malayalam, answer a question or two, and see which schemes you likely qualify for, which papers to
keep ready and where to apply.

**Live site: <https://scheme-sathi-ashen-tau.vercel.app>** (use Chrome to speak to it)

It covers 43 schemes: central ones (farm, pension, insurance, health, mothers, girls, disability,
scholarships, housing, gas, ration and more), and Telangana's and Andhra Pradesh's own pensions,
health cover, free bus travel, cooking gas, rice, housing and scholarships.

It is an independent guide, not a government service. It never asks for Aadhaar or bank numbers.

![The opening screen on a computer: the sun over the fields is the microphone, with the six languages around it](docs/desktop.png)

| On a phone | Speaking to it |
|---|---|
| ![Results on a phone: the benefit passbook and scheme tickets](docs/mobile.png) | ![A sentence is spoken and the matching schemes appear](docs/voice.gif) |

The GIF was recorded with a stand-in microphone that "hears" one fixed sentence.

## What it does

- Listens to one or two sentences and picks out work, state, land, age, income tax and ration card, and,
  where you say them, gender, marital status, disability, a cooking gas connection, a pregnancy, a girl
  under 10 and the loss of an earning member.
- Asks only what could change the answer. Every question can be skipped. A farmer is asked whether the
  farm land is in their name. On rented land PM-KISAN is not counted, and Rythu Bharosa is shown as
  needing one more check.
- Shows the schemes you likely qualify for, those that need one more check, and why. Each likely scheme
  has a "Why you match" line written from its rules, and schemes that fit your life come first, with
  general insurance under "Also available".
- Each scheme shows the day its official source was last read, or says it was not individually checked,
  links that source and has a "Report wrong info" link.
- Opens in the browser's language the first time (English if it is not one of the six), and remembers
  the language you choose.
- Optionally, sign in (with Google, or a name and a PIN of 4 to 8 digits) to see your answers again next time.
- Adds up yearly cash in a "benefit passbook", counting only the largest pension. Pensions, one-time
  money, study and house help, free things, savings and loans and cover are listed apart.
- Lists the papers to carry, to print or send on WhatsApp.
- Where a scheme has an official online or printable form, an Apply button opens it on the government's
  own website. Otherwise a How to apply button shows the steps.
- Reads aloud in all six languages. In Hindi, Telugu, Tamil, Kannada and Malayalam the questions,
  replies and scheme names are recorded (ElevenLabs voice), so they play on any device.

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

## Accuracy tests

`eval/` holds 100 made-up people with the schemes each should be shown, and 60 sentences in English,
Hindi and Telugu with what should be read from each. They are drafts: every entry is marked
`"verified": false` until someone checks it against the official rules, and only verified entries count
in the final numbers.

```powershell
npm run eval
```

```powershell
npm run eval:sentences
```

The first writes [eval/REPORT.md](eval/REPORT.md) and the second [eval/SENTENCES.md](eval/SENTENCES.md).
They need Node (for `npm`) and Python, and nothing to install.

## How it works

```text
you speak or type  ->  browser (speech to text)  ->  POST /api/ask
                                                        |
                     understand.py picks out the details you stated (work, state, land, age ...)
                                                        |
                     rules.py checks every scheme's rules and picks the next question
                                                        |
                     results, amounts, papers and steps  ->  the screens
```

Fixed rules in `backend/rules.py` decide who qualifies. No AI model decides that.

| Folder | What is in it |
|---|---|
| `frontend/` | The website: plain HTML, CSS and JavaScript, with its own copy of the Anek fonts |
| `eval/` | Test personas and sentences, and the scripts that score the rules and the sentence reading |
| `backend/` | The API, the eligibility rules, sentence understanding and `catalog.json` (43 schemes) |
| `api/` | The entry point Vercel uses |
| `frontend/audio/` | Recorded lines, one MP3 each, named after the text |
| `tools/` | `record_voice.py`, which records the lines again after a text change |
| `tests/` | Rules, catalog, understanding, API, recordings, security header and the optional Claude step |

## API

| Request | Body | Answer |
|---|---|---|
| `GET /api/health` | | `{ ok, understanding: "rules" or "claude", schemes, checked_on }` |
| `GET /api/schemes` | | Schemes, documents and states in six languages |
| `POST /api/ask` | `{ text, profile, pending, skipped }` | `{ profile, results, question, understood_by }` |
| `POST /api/match` | `{ profile, skipped }` | `{ profile, results, question }` |

One internet address can make 60 calls a minute to `/api/ask` and `/api/match` together. After that
the answer is status 429 with `{ "error": "Too many requests. Please wait a minute." }`. On Vercel each
running copy of the function keeps its own count.

```text
profile   { occupation, state, land_owned, land_acres, age, pays_tax, bpl,    all optional
            gender, marital, disability, lpg, pregnant, girl_child, lost_earner }
results   [{ id, status: "eligible" | "check" | "not", checks: [{ id, state, field, words?, min?, max? }],
             value: { kind, amount } }]
question  the profile field to ask about next, or null
```

## Privacy and security

- Nothing a person says is stored or written to logs. An error log records only where it happened.
- For the request limit, the server counts calls per internet address, in memory only.
- The site loads nothing from other websites: fonts are served from the site itself, and a
  Content-Security-Policy header in `vercel.json` allows only the site's own files.
- Signing in saves only the answers (work, state, age and the like), encrypted, in that browser. Nothing
  is sent to SchemeSathi's server, and nothing follows the person to another phone.
- "Report wrong information" opens a GitHub issue with the scheme's name in the title, and nothing else.
  Writing the issue needs a GitHub account.
- `frontend/privacy.html` says all this to the people who use the site, and Google's sign-in settings link
  to it. It also says sentences are not sent to an AI company, so change it before setting
  `ANTHROPIC_API_KEY` on the live site.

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

## Sign-in

Two ways, both kept on the device (`frontend/js/account.js`): a name and a PIN of 4 to 8 digits, or Google.

**To turn on "Continue with Google"** (the button stays hidden until then):

1. In the [Google Cloud console](https://console.cloud.google.com/auth/clients), pick or create a project.
   If asked, fill in the Google Auth Platform's app name, support email and audience (External), then
   publish the app so that anyone can sign in.
2. Clients > Create client > Web application.
3. Under **Authorized redirect URIs** add `https://scheme-sathi-ashen-tau.vercel.app/` (with the final
   slash), and `http://localhost:8765/` to try it on your computer.
4. Put the client ID in `frontend/js/config.js`. It is public. The client secret is not used; do not add it.

The button sends the browser to Google's own page and back; no Google script runs on the site. Google
is asked for the person's name only, not the email address.

## Voice support

- Voice input needs an internet connection and works in Chrome, which sends the audio to Google's
  speech service. Edge has had reports of voice input failing.
- The browser only allows the microphone on `https://` sites and on `localhost`.
- On iPhone, use Safari, with Siri and Dictation turned on in Settings.
- Links opened inside apps such as Instagram cannot use the microphone; the app says to open them in a browser.
- Read-aloud plays the recording when there is one, and otherwise uses the device's voices. English
  always uses the device's voice. A scheme's full details are read with the device's voice (Microsoft
  Edge has voices for all these languages); if there is none, the app says so.
- After changing any text the app reads out, record again (only new lines are sent, and never more than
  the account has left that month):

```powershell
$env:ELEVENLABS_API_KEY = "your key"
python tools/record_voice.py --dry-run
python tools/record_voice.py
```

## Known limits

- Only Telangana and Andhra Pradesh have state-specific schemes. Elsewhere the app shows central schemes.
- Each scheme records the day its official source was read (`lastChecked` in `backend/catalog.json`),
  between 26 and 28 December 2026. Ten say "Not individually checked": PM-KISAN, PMFBY, the Kisan
  Credit Card, PM-KMY, PM SVANidhi, PM Vishwakarma, Mudra, the old-age pension, PMSBY and PMJJBY.
- Apply buttons were checked on 27 December 2026. Schemes without a confirmed online form show their
  steps instead, among them Rythu Bharosa, Annadata Sukhibhava, PM Vishwakarma, Atal Pension and most of
  the new state schemes. PM SVANidhi's portal has a revoked security certificate, so it has no Apply
  button yet. The Cheyutha button opens the state portal, where you choose the form.
- The state pensions, the Telangana house scheme and both scholarships always say "please check": they
  have income, land and other limits that the app does not ask about.
- Not confirmed on an official page: whether Cheyutha is taking new applications (some government pages
  also give higher amounts than the ₹2,016 and ₹4,016 shown), how many ₹500 gas refills a year
  Mahalakshmi gives, whether Indiramma applications are open, when NTR Bharosa takes applications next,
  and how Andhra Pradesh students apply for the scholarship.
- The bank insurance forms have no current Tamil or Malayalam version; the English form opens.
- Annadata Sukhibhava's eligibility rules could not be confirmed on an official page, and the app says
  its amount is to be confirmed.
- Not confirmed on an official page for the newer central schemes: whether Telangana has started
  PM Matru Vandana and its registration deadline (its portal was down, so no Apply button); the
  Janani Suraksha amounts in a recent order; the Sukanya Samriddhi rate after December 2026; the papers
  for a self-help group, a ration card and the NMMSS scholarship; whether Ujjwala connections are being
  released now; the 2026-27 rules of YASASVI and whether SC and ST post-matric rates have changed; parts
  of the PM Awas Yojana rules; whether states pay the October 2026 pension rates yet, and whether one
  person can draw two of these pensions; and the dates of the ADIP and Vayoshri camps.
- Each scheme's rules are simplified. Exclusions that are not asked about appear as notes.
- Passbook amounts are estimates from those rules.
- The Hindi, Telugu, Kannada, Tamil and Malayalam wording, including the number words and city
  spellings the app listens for, needs review by native speakers.
- Without a Claude key, sentence understanding knows only common words and phrasings. It reads ages
  said in words ("sixty five") and many cities, but misses some colloquial number forms, smaller towns
  and city names that are also other words; the app then asks.
- A PIN stops a casual look, not someone who has the phone and knows computers; a longer one is harder
  to guess. A forgotten PIN cannot be recovered.
- Andhra Pradesh's Socio Economic Survey 2024-25 says tenant farmers with a CCRC card can get
  Annadata Sukhibhava, but no page read so far sets out the conditions, so on rented land the app
  lists it as needing one more check and does not add it to the total.
- On rented land Rythu Bharosa is shown as needing one more check, with "Ask your Agriculture Extension
  Officer. Some districts include tenant farmers.", and is not added to the total. The government order
  read for this project does not say that; only some district pages mention tenants.

## License

MIT, see [LICENSE](LICENSE). The Anek fonts are by Ek Type under the SIL Open Font License, see
[frontend/fonts/OFL.txt](frontend/fonts/OFL.txt). The recordings in `frontend/audio/` were made on
ElevenLabs' free plan ([elevenlabs.io](https://elevenlabs.io)): they are for non-commercial use only,
with that credit, and are not covered by the MIT licence.

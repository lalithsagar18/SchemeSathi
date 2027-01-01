# SchemeSathi

A voice-based finder for Indian government schemes. Say what work you do, where you live and your age
in English, Hindi, Telugu, Kannada, Tamil or Malayalam, answer a question or two, and see which schemes
you likely qualify for, which papers to keep ready and where to apply.

**Live site: <https://scheme-sathi-ashen-tau.vercel.app>** (use Chrome to speak to it)

It covers 55 schemes: central ones (farming, pensions, insurance, health, mothers, girls, disability,
scholarships, housing, cooking gas, ration and more) and state ones for Telangana, Andhra Pradesh, Tamil
Nadu, Karnataka and Kerala. It is an independent guide, not a government service.

![The opening screen: the sun over the fields is the microphone, with the six languages around it](docs/desktop.jpg)

| Results on a phone | Dark theme | Speaking to it |
|---|---|---|
| ![The benefit passbook on a phone](docs/mobile.jpg) | ![Scheme cards in the dark theme](docs/mobile-dark.jpg) | ![A sentence is spoken and the matching schemes appear](docs/voice.gif) |

The GIF is from an earlier version, recorded with a stand-in microphone that "hears" one fixed sentence.

## What it does

- Picks out the details you state in a sentence or two: work, state, land, age, income tax, ration card,
  gender, marital status, disability, cooking gas, pregnancy, a girl under 10, the loss of an earning member.
- Reads the six languages in their own letters, and common words typed in English letters
  ("mere pati guzar gaye", "naan oru vivasayi"). When it can read nothing, it says so.
- Asks only what could change the answer. Every question can be skipped.
- When you ask for something ("I need a loan", "पेंशन चाहिए"), lists those schemes first.
- Sorts schemes into likely eligible, needs one more check and not eligible, with a "Why you match" line on
  each likely one. A long "one more check" list opens with the three nearest to you.
- Adds up the yearly cash in a "benefit passbook", counting only the largest pension. Yearly money still
  waiting on an answer or a check is listed under the total, not added to it.
- Lists the papers to carry, and shows an Apply button where the government has an online or printable form.
- Says where to get many of those papers, by state, with a link to the office's or portal's page.
- Shows a number to call and a "Check your status" link where an official page gives one.
- Shows when each scheme's official source was last read (or says it was not), links it, and has a
  "Report wrong info" link.
- Reads aloud in all six languages.
- Opens without internet with your last results, and follows your device's dark theme.
- Has a page for every scheme, with search and a filter by state and kind, at
  [/schemes/](https://scheme-sathi-ashen-tau.vercel.app/schemes/). Anyone can read and share them without signing in.
- Lets one signed-in person check for a family member too, keeping each one's answers apart.
- Can be added to the phone's home screen (on iPhone it shows the steps).
- Asks you to sign in, with a name and PIN or with Google, before the finder starts, and keeps your
  answers for next time.

## Architecture

```mermaid
flowchart TB
  subgraph device["On the phone or computer (frontend)"]
    speak["You speak or type"] --> words["The browser turns speech into words"]
    words --> app["The screens (app.js)"]
    worker[("Offline copy of the site<br/>and scheme list (sw.js)")] -.-> app
    saved[("Your answers, in a<br/>locked record")] <--> app
  end
  subgraph server["On Vercel (api and backend, Python with no packages)"]
    web["web.py: the API<br/>120 calls a minute per address"]
    understand["understand.py<br/>reads the details you stated"]
    rules["rules.py<br/>decides who qualifies"]
    catalog[("catalog.json<br/>55 schemes")]
    web -- "words" --> understand --> rules
    web -- "answers" --> rules
    catalog --> rules
  end
  app -- "POST /api/ask or /api/match" --> web
  web -- "results and the next question" --> app
```

Fixed rules in `backend/rules.py` decide who qualifies. No AI model decides that.

| Folder | What is in it |
|---|---|
| `frontend/` | The website: plain HTML, CSS and JavaScript, its fonts, recordings and offline worker |
| `backend/` | The API, the rules, sentence reading and `catalog.json` |
| `api/` | The entry point Vercel uses |
| `tests/` | Unit tests, and `match_profiles.py` |
| `eval/` | Draft test people and sentences, and the scripts that score them |
| `tools/` | `build_pages.py`, which writes the scheme pages and sitemap, `record_voice.py`, which records the spoken lines, and fact-check helpers |

## Run it

You need Python 3.12 or newer. There is nothing to install and the site needs no build step (the scheme pages in
`frontend/schemes/` are written ahead and committed).

```powershell
python run.py
```

Open <http://localhost:8765> in Chrome. On Windows you can double-click `start-schemesathi.bat` instead.

Run the unit tests (a few also use Node, and are skipped without it):

```powershell
python -m unittest
```

Check the matching against your own sample people:

```powershell
python tests/match_profiles.py profiles.json
```

The script prints how many get exactly the schemes you expected, and lists every miss. Add
`--url https://scheme-sathi-ashen-tau.vercel.app` to ask the live site instead. The file looks like this:

```json
[
  { "id": "p001", "about": "Telangana farmer of 35 with 2 acres",
    "profile": { "occupation": "farmer", "state": "TS", "age": 35, "land_owned": true, "land_acres": 2 },
    "expected": ["rythu-bharosa", "kcc"] }
]
```

`expected` lists every scheme the person should see as likely, including those under "Also available".
Scheme ids are in `backend/catalog.json`. Leave out whatever the person has not said.

| Profile field | Values |
|---|---|
| `occupation` | `farmer`, `vendor`, `artisan`, `student`, `other` |
| `state` | Two letters, such as `TS` or `AP` |
| `age` | A whole number from 1 to 120 |
| `land_acres` | A number |
| `gender` | `woman`, `man`, `transgender` |
| `marital` | `married`, `widowed`, `single` |
| `land_owned`, `pays_tax`, `bpl`, `disability`, `lpg`, `pregnant`, `girl_child`, `lost_earner` | `true` or `false` |

## Privacy

**Nothing you say or type is stored or logged on SchemeSathi's server, your saved answers stay in your own
browser, and the site never asks for Aadhaar or bank numbers.** Your browser turns speech into words with its maker's service
(Google's, in Chrome). You sign in before using the finder; on a shared phone, sign out when you finish.
A wrong-information report is different: you send it yourself, through a Google Form, and the site's owner
reads it. The full page is [frontend/privacy.html](frontend/privacy.html).

## Limits

- Only Telangana, Andhra Pradesh, Tamil Nadu, Karnataka and Kerala have state schemes. Elsewhere the app shows
  central ones and says so on the results. The lists are not complete: Tamil Nadu's Chief Minister's health insurance, Karnataka's Anna
  Bhagya and social security pensions, and Kerala's Snehapoorvam, rubber support price and LIFE housing are
  left out because their terms could not be confirmed.
- The rules are simplified, and passbook amounts are estimates. The government office decides.
- 22 of the 55 schemes are only ever shown as "needs one more check", because they depend on things the app
  does not ask (income, marks, social category, house and the like): the state pensions, the house schemes,
  the scholarships and student schemes, ADIP, Vayoshri, PM Matru Vandana, the self-help group, Magalir
  Urimai, Gruha Lakshmi, Yuva Nidhi and Kerala's health cover.
- Sources were read between 26 and 30 December 2026, and every card shows its date. Apply buttons were checked
  on 27 December 2026, and those of the Tamil Nadu, Karnataka and Kerala cards on 29 December 2026. Helpline
  numbers, status pages, where to get papers and the two scholarships below were read on 1 January 2027.
- The NMMSS and class 12 (CSSS) scholarships closed for 2026-27 on 31 December 2026, with no extension on the
  National Scholarship Portal the next day, so they have no Apply button. Put `apply` back in
  `backend/catalog.json` when the portal reopens (it opened in early June in 2026).
- 22 schemes have no call button, because no official page gave a number that fits them.
- "Where to get it" covers 18 kinds of paper, and only where an official page said so. Some rest on one
  district's page: the ration card in Karnataka (Dharwad), Andhra Pradesh (Anakapalli) and Kerala (Kozhikode),
  Andhra Pradesh's caste, birth and death certificates (Kakinada) and Telangana's farmer ID (Wanaparthy).
  Karnataka's food department site was down, so whether it takes new ration card applications now is not
  confirmed.
- The Kisan Credit Card's 7% interest subsidy is shown up to ₹3 lakh, as in RBI's circular of 13 January 2026.
  A rise to ₹5 lakh was announced in 2025; change the card when RBI issues it.
- The free bus and free gas sources in Andhra Pradesh had expired security certificates on 29 December 2026,
  and their cards say so. Remove `certExpired` in `backend/catalog.json` once they are renewed.
- No person has checked the scheme facts yet. `docs/fact-check.csv` lists every amount and rule beside its
  official source for that, and `docs/fact-check-papers.csv` every "where to get it" beside the page it was
  read on (`python tools/fact_check.py` rewrites both).
- One internet address can ask 120 times a minute. People on one mobile network can share an address. On the
  live site a Vercel firewall rule enforces this across all running copies. That rule is set in the Vercel
  dashboard, not in this repository, and a very fast burst can get well past 120 before it takes effect.
- Without internet the site shows only your last results, after you sign in with your PIN: no new questions,
  and recorded lines may not play. A Google sign-in needs internet.
- Voice input needs internet and works best in Chrome (on iPhone, Safari with Siri and Dictation on). Links
  opened inside apps such as Instagram cannot use the microphone.
- Many spoken lines have no recording yet, scheme details among them (`python tools/record_voice.py --dry-run`
  counts them). The device's own voice reads those. If it has none for the language, they are not read and the
  Listen button says so.
- The Hindi, Telugu, Kannada, Tamil and Malayalam wording was proofread by AI on 30 December 2026 (only the
  riskiest lines in Kannada) and still needs review by native speakers. `docs/review/` has
  one sheet per language for that, and `docs/review/start-here/` has only the most-seen lines, for a
  reviewer with little time (`node tools/review_sheets.js` rewrites both).
- Voice has not been tried on a real phone by anyone yet. [docs/phone-test.md](docs/phone-test.md) is a
  10-minute check.
- Sentences are read by pattern matching, which knows common words and phrasings only, and fewer of them
  typed in English letters. A reply to "What work do you do?" that it cannot read is noted as "Other work".
  A relative's job ("my husband is a farmer") is told apart from your own only in common phrasings.
- In Kerala, a woman whose husband has been missing for 7 years and who answers "Married" is not shown the
  widow pension that covers her.
- A PIN stops a casual look, not someone who has the phone and knows computers. A forgotten PIN cannot be
  recovered.

<details>
<summary>What could not be confirmed on an official page</summary>

- The age from which single women in Andhra Pradesh get the pension (the state's own page, which the card
  follows, looks out of date), whether Telangana's ₹500 cylinder needs the connection in a woman's name, and
  whether Hyderabad's City Ordinary and Metro Express buses are free for women.
- Whether transgender persons get PM Matru Vandana, Janani Suraksha, Ujjwala, the self-help group scheme and
  the widow pension (the app treats them as women there); a proposed change to the Antyodaya ration amount;
  whether PM Vishwakarma takes new applications; and the money limit for Vayoshri aids, on which two official
  documents differ, so the card shows none.
- Whether Cheyutha is taking new applications (some government pages also give higher amounts than the ₹2,016
  and ₹4,016 shown), how many ₹500 gas refills a year Mahalakshmi gives, whether Indiramma applications are
  open or leave out government employees and income-tax payers, when NTR Bharosa takes applications next, and
  how Andhra Pradesh students apply for the scholarship.
- Annadata Sukhibhava's eligibility rules; the app says its amount is to be confirmed. Andhra Pradesh's Socio
  Economic Survey 2024-25 says tenant farmers with a CCRC card can get it, but no page read so far sets out
  the conditions, so on rented land it needs one more check and is not added to the total.
- Rythu Bharosa for tenant farmers. The government order read for this project does not say it; only some
  district pages mention tenants. On rented land it needs one more check and is not added to the total.
- Whether Telangana has started PM Matru Vandana and its registration deadline (its portal was down, so no
  Apply button); the Janani Suraksha amounts in a recent order; the Sukanya Samriddhi rate after December
  2026; the papers for a self-help group, a ration card and the NMMSS scholarship; whether Ujjwala
  connections are being released now; the 2026-27 rules of YASASVI and whether SC and ST post-matric rates
  have changed; parts of the PM Awas Yojana rules; whether states pay the October 2026 pension rates yet, and
  whether one person can draw two of these pensions; and the dates of the ADIP and Vayoshri camps.
- Schemes without a confirmed online form show their steps instead, among them Rythu Bharosa, Annadata
  Sukhibhava, PM Vishwakarma, Atal Pension and most of the newer state schemes. PM SVANidhi's portal had a
  revoked security certificate, so it has no Apply button. The Cheyutha button opens the state portal, where
  you choose the form. The bank insurance forms have no current Tamil or Malayalam version.
- Whether Tamil Nadu's Magalir Urimai is taking new applications. The official pages read name no papers for
  Tamil Nadu's free bus and no full list for Pudhumai Penn or Magalir Urimai.
- Kerala's Karunya health scheme registers no new families. The 180-days-without-a-job rule of Karnataka's
  Yuva Nidhi is on the Kannada version of its official page, not the English one.
- Numbers left out: Rythu Bharosa (an office landline on a page nothing links to), Telangana's ₹500 cylinder
  (the consumer line's page does not mention the scheme), Yuva Nidhi (its page gives two different numbers),
  Pudhumai Penn's 14417 (not seen on its portal), PM Awas Urban (an office landline only) and the Kisan Credit
  Card (only the JanSamarth portal's support line).
- Status links left out where the page would not open (PM Matru Vandana, the scholarship payment page), is the
  same page as Apply (PM-JAY, crop insurance), or is not a status check (the ration card's state report pages).

</details>

## How schemes are updated

Nothing updates by itself. Amounts and rules change only when someone edits the catalog:

1. Read the official page or government order. The tests accept only `.gov.in` and `.nic.in` pages and a few
   official portals.
2. Edit `backend/catalog.json`: the rules, amounts and text in all six languages, papers, steps, apply link
   and `sourceUrl`. Set `lastChecked` to the day you read the source, or `null` if you did not; the card then
   says "Not individually checked". A `helpline` needs `helplineSource`, the official page it was read on;
   `statusUrl` is the official page where a person can look up their own application. Where a paper is got is
   under `places` and `getting`; each `getting` entry names the official page it was read on.
3. A kind of rule that does not exist yet also goes into `backend/rules.py`.
4. Run `python -m unittest`. It fails on a missing language, source or unofficial link.
5. Run `python tools/build_pages.py` (needs Node) to rewrite the scheme pages and the sitemap. A test fails until
   you do.
6. If a question or a scheme name changed, record it again (see below).
7. Push to `main`. Vercel publishes it, and phones pick it up the next time they are online.

A new scheme goes in only after its amounts and rules have been read on an official page.

## Accuracy test result

Run on 29 December 2026 against the 100 made-up people in `eval/personas.json`.

**These are draft numbers, not an accuracy claim: 0 of the 100 people have been checked against the official
rules by a person.** The expected lists were written while building the app.

| | Result |
|---|---|
| People shown exactly their expected list as "likely" | 68 of 100 |
| Expected schemes shown as "likely" | 469 of 506 (92.7%) |
| Schemes shown as "likely" that were expected | 469 of 478 (98.1%) |

All 37 expected schemes not counted as "likely" were still listed, under "needs one more check"; 35 of them
have a condition the app does not ask about. The 9 extra ones were the Kisan Credit Card (3), crop insurance
(3), Rythu Bharosa, PM SVANidhi and Mudra (1 each).

Reading 60 draft sentences in English, Hindi and Telugu (none verified) got occupation right in 58, age in
60, state in 58 and gender in 60.

The 50-profile run with `tests/match_profiles.py` has not been done yet: it waits for the profile file.

To run these again (needs Node for `npm`): `npm run eval` writes [eval/REPORT.md](eval/REPORT.md), and
`npm run eval:sentences` writes [eval/SENTENCES.md](eval/SENTENCES.md).

## For developers

### API

| Request | Body | Answer |
|---|---|---|
| `GET /api/health` | | `{ ok, understanding: "rules" or "claude", schemes, checked_on }` |
| `GET /api/schemes` | | Schemes, documents and states in six languages, and each scheme's conditions |
| `POST /api/ask` | `{ text, profile, pending, skipped }` | `{ profile, results, question, understood_by, understood, need? }` |
| `POST /api/match` | `{ profile, skipped }` | `{ profile, results, question }` |

`/api/ask` and `/api/match` together allow 120 calls a minute from one address, then answer status 429. The
app's own answer is `{ "error": "Too many requests. Please wait a minute." }`; on the live site the firewall
answers first, in plain text.

### Offline, dark theme and the report link

- `frontend/sw.js` asks the network first and keeps a copy for when there is none. A new file the page needs
  goes into its `FILES` list (a test checks this). A scheme's own page is also kept once it has been opened.
- The dark colours are one block in `frontend/css/styles.css`, under `prefers-color-scheme: dark`.
- "Report wrong info" opens a Google Form that needs no account, with the scheme's name filled in; the
  reports are in the form's Responses tab. The link is `SS.REPORT_LINK` in `frontend/js/config.js`, where
  `{scheme}` becomes the scheme's name. If you point it elsewhere, change the privacy page and this file too.

### Deploy

The live site runs on Vercel and is connected to this repository, so every push to `main` updates it. To
deploy a copy, import the repository in Vercel and press Deploy, with no settings to change. `vercel.json`
serves `frontend/` as the website and sends `/api/...` to `api/index.py`.

### Continue with Google

1. In the [Google Cloud console](https://console.cloud.google.com/auth/clients), pick or create a project. If
   asked, fill in the app name, support email and audience (External), then publish the app.
2. Clients > Create client > Web application.
3. Under **Authorized redirect URIs** add `https://scheme-sathi-ashen-tau.vercel.app/` (with the final slash),
   and `http://localhost:8765/` to try it on your computer.
4. Put the client ID in `frontend/js/config.js`. It is public. The client secret is not used; do not add it.

The button sends the browser to Google's own page and back; no Google script runs on the site, and Google is
asked for the person's name only.

### Recording the spoken lines

Only new lines are sent, and never more than the account has left that month:

```powershell
$env:ELEVENLABS_API_KEY = "your key"
```

```powershell
python tools/record_voice.py --dry-run
```

```powershell
python tools/record_voice.py
```

### Optional: reading sentences with Claude

With an `ANTHROPIC_API_KEY` on the server, Claude (`claude-opus-5-6`) reads sentences instead of the
patterns, which copes better with mixed-language speech. It only reports what you said about yourself; the
rules still decide, and the patterns answer if the call fails. Your sentence is then sent to Anthropic with
long numbers removed, so update the privacy page first. Each call costs money, so set a spend limit. On your
own computer also run `pip install -r requirements.txt`.

## License

MIT, see [LICENSE](LICENSE). The Anek fonts are by Ek Type under the SIL Open Font License, see
[frontend/fonts/OFL.txt](frontend/fonts/OFL.txt). The recordings in `frontend/audio/` were made on
ElevenLabs' free plan ([elevenlabs.io](https://elevenlabs.io)): they are for non-commercial use only, with
that credit, and are not covered by the MIT licence.

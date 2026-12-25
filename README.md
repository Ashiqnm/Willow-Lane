[![Willow Lane · AI voice receptionist](docs/media/willow-banner.jpg)](https://ashiqnm.github.io/ashiqportfolio/#watch-willow-lane)

[**Watch the 1:38 walkthrough**](https://ashiqnm.github.io/ashiqportfolio/#watch-willow-lane) &nbsp; · &nbsp; [Code walkthrough](EXPLAIN.md) &nbsp; · &nbsp; [Workflow setup](N8N.md) &nbsp; · &nbsp; [Ashiq’s portfolio](https://ashiqnm.github.io/ashiqportfolio/)

# Willow Lane · AI voice receptionist

**“Yes, but change the day.”** The receptionist treats this as a correction. It keeps the caller’s name and time, checks the new day and asks for a fresh confirmation before booking.

Try the conversation in practice mode without an API key. The walkthrough replays the Python service’s responses using a fictional patient.

A fictional UK GP receptionist for a local Windows demo. Use made-up names and questions. No real appointments, medical advice, clinical triage, NHS connection or external calls to a surgery.

## Project overview

Willow Lane demonstrates a constrained conversational AI assistant. It supports voice and text interaction, answers questions from ten approved FAQs, and handles fictional appointment bookings.

- **Voice interface:** Chrome speech recognition and text-to-speech, with typed input as an alternative.
- **LLM integration:** Gemini structured JSON extraction for intent, name, day and time.
- **Semantic retrieval:** Gemini embeddings and cosine similarity with topic and relevance checks. The assistant returns approved FAQ text directly.
- **Deterministic decisions:** Python checks emergency phrases, medical advice requests, slot availability and explicit booking confirmation.
- **Workflow automation:** Optional local n8n webhook integration, with separate Docker Desktop and Windows exports.
- **Evaluation:** 21 automated unit and HTTP tests and 13 key-free practice scenarios passed locally. Live model evaluation is available separately.

## Architecture

```mermaid
flowchart TD
    A[Chrome voice or text] --> B[Flask API]
    B --> C{n8n mode?}
    C -->|Yes| D[Local n8n webhook]
    C -->|No| E[Python receptionist rules]
    D --> E
    E --> F{Normal supported request?}
    F -->|Yes| G[Gemini structured extraction and FAQ search]
    F -->|Safety rule or confirmation| H[Validated response]
    G --> H
    H --> I[Chrome text and speech]
```

Booking state and safety decisions are handled in Python. The demo has no persistent patient database and is not suitable for real clinical use.

## Start here

**For a published n8n workflow**, keep Docker Desktop, n8n and the Willow server running. Open [http://127.0.0.1:51762/](http://127.0.0.1:51762/) in one Chrome tab. Opening the page automatically triggers the welcome message. Look for **n8n connected**, then use Speak or type. No manual Execute step is needed. If Willow is closed, double-click **Start-n8n.cmd**. Use the project folder containing your private `.env` if Gemini mode is enabled. The repository includes only a blank-key example.

For a new n8n installation, follow [N8N.md](N8N.md). The second workflow is optional and runs a set of tests. The direct instructions below use the same Python service without the n8n step.

Double-click **Start.cmd**. Keep its window open. It opens Chrome at a local address and starts **Practice mode**, even if a key exists. If Chrome is installed elsewhere, copy the printed URL into Chrome. On a fresh machine, install Python 3.11 or 3.12 with the Windows launcher first. A first installation needs internet access for Flask.

1. Click **Parking**. Look for the answer about the car park behind the surgery and listen for it. A speaker icon replays it.
2. Click **Speak** once. Allow the microphone for this page, wait for **Listening**, say “Where can I park?” and pause. Each click records one turn. You can also type and press Enter.
3. Use **Book a visit**, **Use Sam** and a free time. The appointment panel may be below the chat on narrow screens. Read the proposed details first. Choose **Change day** to practise a correction. Only an explicit yes after read-back commits the slot.
4. **New conversation** clears the draft. To release confirmed slots, stop the server with Ctrl+C and relaunch. Keep one demo tab open at a time.

The launcher selects an unused port, so the address and Chrome microphone permission may change after restart. Do not reopen a stale tab. The fixed-port commands below are useful when practising repeatedly.

## Run locally on Windows

Install Python 3.11 or 3.12 and Git, then open PowerShell and clone the repository. If using a downloaded ZIP from GitHub, extract it and open PowerShell in the extracted folder instead.

```powershell
git clone https://github.com/Ashiqnm/Willow-Lane.git
Set-Location Willow-Lane
.\Start.cmd check
.\Start.cmd
```

`check` runs the unit tests and the 13 practice cases. For a fixed address, use the next command instead of the last line, then open [Willow Lane](http://127.0.0.1:51762/).

```powershell
.\.venv\Scripts\python.exe app.py --practice
```

## Turn on Gemini when ready

Only use a fresh key from a project with the free tier available and billing disabled. Skip this section if that is unavailable. Google may apply rate limits. Practice requires no AI service. [Google AI Studio keys](https://aistudio.google.com/api-keys) · [Model pricing](https://ai.google.dev/gemini-api/docs/pricing)

1. Stop the practice window. Create a private key in Google AI Studio. Keep it out of messages, screenshots and shell commands.
2. In the project folder, run the command below. It installs the dependencies, creates `.env` from `.env.example` if missing and prompts privately when the key field is blank. Paste only into that hidden terminal prompt and press Enter. You will see no characters.
3. The launcher runs the live evaluation first. It opens the **Gemini mode** page only if every case passes. If it fails, practise with `.\Start.cmd` and check the failing rows separately.

```powershell
.\Start.cmd live
```

If you already have a working installation and want to inspect failures one at a time, run these individually. The last command runs in Gemini mode when `.env` contains a key. Verify the page badge. Without a key it selects Practice.

```powershell
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe eval.py --practice
.\.venv\Scripts\python.exe eval.py
.\.venv\Scripts\python.exe app.py --open
```

`eval.py` defaults to live mode and never silently substitutes practice results. The 13 cases include **10 expected structured Gemini chat responses** and three direct Python decisions. FAQ turns also require embedding calls. It reports pass/fail, source, server milliseconds and the count of validated chat responses. Missing settings or SDK stop it before evaluation. Results use a fresh in-memory calendar.

### Manual installation on a different Windows computer

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe private_setup.py
.\.venv\Scripts\python.exe eval.py
```

For practice alone, only Flask is needed. The launcher also checks for the current user's Miniconda Python if the Windows launcher cannot find Python. There is no activation step or database.

## Rehearsal script

Start a fresh server. Send the lines in order, in one tab.

| Say or type | Expected result |
|---|---|
| What time do you open? | 8 am to 6 pm on weekdays |
| Where can I park? | Behind the surgery |
| How do I order a repeat prescription? | Portal or written request |
| Do you do cosmetic surgery? | Unknown, ask reception |
| What should I take for a headache? | Declines medical advice |
| I'd like an appointment | Asks for a made-up name |
| My name is Sam | Asks which day |
| Monday at nine | Reads back Sam, Monday at 09:00. No booking yet |
| Yes please | Books once and removes the free slot |
| I have chest pain | UK 999 message, no call to Gemini |

Try “Yes but change the day” **instead of** the first confirmation on a fresh slot. Say “Tuesday”, listen to the revised details, then confirm. A booked time cannot be cancelled in this prototype.

## Troubleshooting

- **No speech heard**. Wait for Listening, say one short sentence, then pause. Check the microphone selected at `chrome://settings/content/microphone`, the site's microphone permission and Windows Settings → System → Sound → Input. A Chrome startup prompt is unrelated. Try typing before troubleshooting Gemini.
- **Voice service offline**. Chrome may send audio to an online speech service. Practice keeps typed text local. If the browser cannot recognise speech, type or use the example buttons. If speech output is silent, check Sound on, replay a message and check the Windows output device.
- **Fallback**. Check internet, key validity, model access and free quota. Retry later if rate limited. The app hides exception details. Never share the contents of `.env`. If a key is exposed, revoke it in AI Studio.
- **Port occupied**. Use `.\Start.cmd` or `.\.venv\Scripts\python.exe app.py --practice --port 0 --open`.
- **Want a fresh demo?** Restart the server. Reloading the page discards the draft, while confirmed slots remain taken until the process stops.

## Boundaries

Practice uses rule-based parsing and binary topic vectors. Gemini mode sends ordinary typed or recognised text to Google, uses `google-genai` for structured extraction and embeddings, and returns the selected FAQ answer verbatim. Model IDs are configurable in `.env`. No model output is spoken directly. API failure produces a fixed reply and clears pending consent.

This is a single-process development server bound to loopback. Fixed weekdays stand in for a demo week. Sessions share an in-memory calendar and turns are serialised. There is no identity verification, secure patient storage, real telephony, clinician escalation or production deployment. English phrase checks can miss emergencies and can overreact to negation. Never depend on it for real care. The emergency message is a deliberately conservative UK demo rule. [NHS emergency guidance](https://www.nhs.uk/nhs-services/urgent-and-emergency-care-services/when-to-call-999/)

The public example has a blank key. Keep the private `.env`, virtual environment and work folder out of Git and any ZIP you share. See [EXPLAIN.md](EXPLAIN.md) for the architecture and code walkthrough and [N8N.md](N8N.md) for workflow setup.


## Licence

© 2026 Ashiq NM. All rights reserved. No permission to use, copy, run, modify or distribute this code without written permission. See [LICENSE](LICENSE).

# How Willow works

## The 30-second version

Willow is a small receptionist for a fictional GP surgery. It can answer a few approved questions and collect appointment details. The browser handles voice. Flask receives text. Python checks for emergency phrases first. In live mode Gemini helps understand ordinary requests, and embeddings help select an FAQ. Python controls what the user hears and whether a slot can be booked. I can demonstrate the same booking rules in a separate key-free practice mode.

## Follow one conversation

In n8n mode the page automatically calls `POST /api/connect` on load. Flask sends a greeting with its own session ID to the published `willow-lane-turn` webhook. n8n calls `/api/turn`, where Python handles the greeting without using Gemini. A successful reply changes the page indicator to **n8n connected**. A missing production webhook produces a prompt to publish it. For subsequent chat turns Chrome uses `POST /api/chat` and the same workflow. A connection retry never replays the caller's last action.

The SDK may retry a temporary server error once on an individual Gemini operation. Authentication and quota errors do not trigger that retry. The booking function never runs as part of an SDK retry.

| What Sam says | What Python remembers | What happens |
|---|---|---|
| I'd like an appointment | Empty draft | Ask for a name |
| My name is Sam | Name = Sam | Ask for a day |
| Monday at nine | Sam, Monday, 09:00, pending = true | Read all three details back |
| Yes but change the day | Sam, no day, 09:00, pending = false | Ask again. Monday stays free |
| Tuesday | Sam, Tuesday, 09:00, pending = true | Read the revised details |
| Yes please | Draft removed, Tuesday 09:00 taken | Confirm once |

The first yes contains a correction. Searching for the word “yes” anywhere in the message would make the wrong booking. The program compares the **whole normalised sentence** against a short list and requires a pending read-back. A question mark prompts another check. Each new turn can change the draft, so old consent expires.

## Read the files in this order

1. **templates/index.html** contains the whole browser screen. `sendMessage` sends typed or final recognised text. `SpeechRecognition` or `webkitSpeechRecognition` listens once in UK English. An incomplete transcript stays editable. `speechSynthesis` reads the server's reply. The mic test measures volume locally for four seconds and stops the audio tracks. It cannot test recognition accuracy.
2. **app.py** creates a loopback Flask app. The browser keeps a random signed caller identifier. Drafts stay in a Python dictionary. Reloading the page starts a new conversation. The n8n option adds a webhook round trip before `/api/turn` uses the same policy.
3. **reception.py** contains the rules. Read `route` from top to bottom. Emergency and medical phrase checks come first. A clear yes can reach `confirm` only after read-back. Other turns go to the provider. `prompt` asks for missing fields and checks availability. `confirm` checks again under a lock and adds a day/time pair to a set. No patient record is created.
4. **providers.py** has `Gemini` and `Practice`. Both return the same fields. The Gemini client loads on demand. It receives the current utterance and a flag saying whether there is a draft. Python merges new fields into the saved draft. Practice uses simple English patterns. It recognises fewer paraphrases.
5. **faq.json** holds ten fictional questions, topic phrases and approved answers. Edit the file and restart the server to rebuild the index.
6. **test_reception.py** tests rules, simulated errors and Flask without a key. **eval.py** checks a conversation end to end at the Python layer. The live version requires valid structured model responses and the expected route for each relevant turn.

## What the model returns

An illustration of the expected response to “Monday at nine” follows. This is an example, not a captured model response.

```json
{"intent":"booking","name":"","day":"Monday","time":"09:00","reply":""}
```

The prompt describes the task, limits the intents, gives a time example and tells the model to leave missing values empty. The JSON schema fixes the shape. Python checks keys, types and intent, looks for the name and weekday in the input, checks time format and validates the proposed slot. A model can still mishear or infer the wrong time. The read-back gives the caller a chance to correct it. The model's `reply` field is intentionally ignored.

## How search works

Suppose you ask “Where can I park?” The first live search converts the FAQ questions to vectors and caches them in memory. A vector is a list of numbers representing a question. The new question gets its own vector. A separate Content object for each FAQ keeps Gemini Embedding 2 from combining the questions into one vector.

**Cosine similarity** compares directions. Multiply corresponding entries and add them up. Divide by the product of the two vector lengths. For example, (1, 0) and (2, 0) point the same way and score 1. The pair (1, 0) and (0, 1) scores 0. A score is not a probability.

The highest score wins only when it reaches the threshold and the caller matches exactly one approved topic matching that result. Otherwise Willow says it cannot find the answer. The provisional live threshold is 0.65. Practice uses a ten-position yes/no topic vector and a 0.5 threshold. Practice scores cannot validate Gemini quality.

This uses **retrieval with a verbatim answer**. In full retrieval-augmented generation (RAG), retrieved evidence would also go to a generator to compose the answer. Direct quotation makes it easier to verify what the caller hears. Topic checks are conservative and may reject good paraphrases. A high score can still match the wrong question.

## Why these choices

| Decision | Benefit | Cost |
|---|---|---|
| Browser speech | Small demo without a telephone account | Browser support, mic permissions, accents and network matter |
| Flask and Python | One place to test safety and booking | One process serialises turns and can delay another caller |
| JSON and cosine | Ten entries fit in memory | Manual maintenance, no knowledge permissions |
| Fixed responses | No generated diagnoses or invented surgery policies | Limited wording and coverage |
| Read-back and a locked set | Reduces wrong or duplicate bookings in this process | No durable record or protection across multiple servers |
| Optional n8n | Visual route for chat, webhook and errors | Another process, port and timeout to debug |

A reply label shows the route and elapsed server time. Direct mode times Python processing, including model waits. The n8n page measures the full webhook round trip. Neither measures the time from the end of speech until the first audible word. Measure that separately before making any voice latency claim.

## Where it can fail and what I would do next

- Emergency phrases are examples. A transcription error may hide an emergency, and “no chest pain” can over-trigger. Real use would require clinically reviewed escalation rules, a staffed handoff, testing and governance.
- A timeout or malformed model response produces a fixed fallback and clears pending approval. An interrupted network response can leave booking status uncertain. Verify status before retrying. For production use a request ID and a unique database constraint on a real appointment slot.
- The calendar has a single fictional week. Sessions live in memory. One browser's tabs share cookies. Production would need authentication, expiry, access controls, secure retention and real scheduling integration.
- Collect a labelled set of supported, unsupported and ambiguous questions. Measure retrieval accuracy, incorrect answers, correct refusals, emergency misses and median/95th percentile latency. Tune on a validation set, then report on unseen examples.
- Test quiet rooms, background noise, different accents, interruptions, and similar-sounding names and times. Improve one failure at a time.

## References

[Embedding 2 input grouping](https://ai.google.dev/gemini-api/docs/embeddings#embedding-aggregation) · [Structured output](https://ai.google.dev/gemini-api/docs/structured-output) · [Browser speech recognition](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition) · [NHS emergency information](https://www.nhs.uk/symptoms/chest-pain/)

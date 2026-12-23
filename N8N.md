# Run Willow in local n8n

## Use the published app

Open [http://127.0.0.1:51762/](http://127.0.0.1:51762/) in Chrome. Each page load posts a greeting through the production webhook. Each recognised or typed message triggers that workflow again. **n8n connected** means the greeting completed a round trip to Python. It does not check Gemini quota. Click **Parking** to check live retrieval. The greeting and connection retry use separate sessions and cannot confirm appointments.

The editor can stay closed. Docker Desktop, your n8n container and the Python service must remain running. If you restart Windows, start Docker and the n8n container, then run **Start-n8n.cmd**. The browser opens automatically. Only one receptionist workflow should be published for this path. No MCP access or manual Execute step is required. If Chrome shows **n8n offline**, check the message and click **Retry** after fixing the connection.

## If n8n runs in Docker Desktop

1. Leave your existing Docker n8n instance running. Close the old Willow server, then run **Start-n8n.cmd** from the updated project. This loads Flask's allowance for the Docker hostname and reuses the private key already in this folder. A new copy of the project has no key. Use **Start-Gemini-n8n.cmd** for initial key setup.
2. In the existing workflow, open **Python safety, FAQ and booking** and change only the URL to `http://host.docker.internal:51762/api/turn`. Keep POST and the JSON body. In the checker make the same change in **Run one turn at a time**. Save each workflow. Alternatively, import **Willow_Lane_Docker.json** and **Willow_Lane_Docker_Checks.json** as separate workflows. Only one receptionist should be published on the same webhook path.
3. Ask “Where can I park?” in the n8n chat. Inspect the final node for **source = faq/parking** and **mode = Gemini**. If it says **bridge-offline**, check the input error and ensure Willow is still running. An HTTP 400 with the Docker hostname can mean the previous Python process is still running. A model **fallback** means the request reached Python but processing failed.
4. Once chat works, publish the receptionist and test Chrome on [the local voice page](http://127.0.0.1:51762/). Keep n8n on [localhost](http://localhost:5678/). The Docker hostname belongs only in the HTTP Request nodes. Keep the private .env file on Windows.

The Windows server stays bound to loopback. [Docker Desktop host networking](https://docs.docker.com/desktop/features/networking/networking-how-tos/) explains how the container reaches the host. Both Docker exports imported in an isolated n8n profile. Flask accepted all 13 practice turns using the Docker Host header. The existing workflow was also tested on the published local Docker route.

## If n8n runs directly on Windows

**Willow_Lane_n8n.json** contains the complete n8n workflow. Keep the Python project alongside it. The HTTP Request node calls the Flask app on the same Windows computer. This design keeps one set of booking and safety rules.

## Choose the launcher

| What you want | Double-click |
|---|---|
| No-key n8n practice | **Start-n8n.cmd** with the default blank key |
| Set up Gemini and connect n8n | **Start-Gemini-n8n.cmd** |
| Start the installed n8n editor if needed | **Open-n8n.cmd** |

For Gemini, use a fresh free-tier key with billing off. The launcher installs the SDK, then asks for the key in a **hidden terminal prompt**. Paste once and press Enter. Nothing appears as you paste. A key already saved locally is reused. Never put it in a workflow node, chat, browser text box or screenshot. Both workflows call the same local Python service. The key never needs to enter n8n.

## First run

1. Keep the project folder intact. If you downloaded a ZIP, extract it. Double-click **one** Python launcher from the first two rows above. Leave its black window open. It starts the Python service and opens [Willow](http://127.0.0.1:51762/). The browser needs the next steps before the conversation will work.
2. Open [local n8n](http://localhost:5678/). If it is closed, double-click **Open-n8n.cmd** first and wait until the editor is ready. This uses your installed Windows n8n. Use your local account or complete the normal first-run setup. Do not start a second copy if one is already running.
3. Create a blank workflow. In the upper-right **…** menu choose **Import from File**, select **Willow_Lane_n8n.json** and save it.
4. Click **Execute workflow** for a single “Where can I park?” test. Inspect the last node. Look for `faq/parking` and the answer about the car park. If you see `bridge-offline`, the Python service is unreachable.
5. Use **Open chat** in n8n to type a practice conversation. Use one chat session for “I'd like an appointment”, “My name is Sam”, “Monday at nine” and “Yes please”. For voice, switch the workflow to **Active** or **Publish** and return to the Willow page. Look for **n8n + Practice** and click **Parking** first.
6. Try **Test mic**, then **Speak**. Wait for Listening. If Chrome hears nothing, click in the text box, press **Windows + H**, dictate and press Enter. Browser audio does not pass through n8n. Only the text and a random session ID are sent to the local workflow.

If you previously opened **Start.cmd**, that is the direct practice page on a different port. Use **Start-n8n.cmd** for the connected page. Each server has its own calendar. Restarting the Python service clears booked slots.

## What runs where

| Part | Responsibility |
|---|---|
| Test a parking question | A manual trigger uses a fixed synthetic question |
| Chat with Willow | The n8n editor supplies chatInput and sessionId |
| Voice or text from Chrome | A production Webhook accepts POST at `/webhook/willow-lane-turn` |
| Prepare caller turn | Normalises the inputs into one text and sessionId pair and checks the format |
| Python safety, FAQ and booking | POST to `http://127.0.0.1:51762/api/turn`. Python checks emergency phrases before Gemini, manages the draft, searches FAQs and confirms free slots |
| Return reply and timing | Puts the response into output for n8n chat and preserves the full JSON for the page |

The browser posts to Flask's `/api/chat`. Flask forwards that request to the fixed local n8n webhook. n8n calls `/api/turn`, which runs the policy once. These different routes prevent a loop. Voice output is generated by Chrome. No API credential is in the JSON. Python uses the local `.env`. If a key exists, the connected launcher selects Gemini. A blank key selects Practice.

## Test in PowerShell

With both local servers running and the workflow active, run this command. The answer should contain `faq/parking`.

```powershell
$body = @{ text = 'Where can I park?'; sessionId = 'sam-test' } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:5678/webhook/willow-lane-turn' -ContentType 'application/json' -Body $body
```

Use the same sessionId for follow-up turns. For a different caller choose a new sessionId.

## Second workflow for automated tests

Create a **second blank workflow** and import **Willow_Lane_Checks.json**. Save it. Use a fresh Python server with Monday at 09:00 still free. Click **Execute workflow** once. Open **Score each reply** and look at Table view. Expect 13 rows showing the question, expected route, actual route, milliseconds and PASS or FAIL. The mode column distinguishes Practice from Gemini. Check that every row reports the intended mode. The checker does not need activation.

This workflow calls the Python endpoint directly, one turn at a time. It creates a fictional appointment for Sam, so **restart the Python service after the check**. In live mode this consumes Gemini quota. If a row says fallback, check the key, free quota and connection. For a stricter count of validated live model responses run ` .\.venv\Scripts\python.exe eval.py` in the project folder. Keep the output separate from Practice scores.

## Common issues

- **Workflow offline or 404**. Confirm that the workflow is Active or Published on port 5678. The page uses the production URL. The one-time test listener is separate. Wait for n8n to finish activating the workflow.
- **No spoken sound in n8n chat**. The built-in chat is for typing. Use the Willow browser page on port 51762 for audio.
- **Wrong host**. Use the Docker exports for Docker Desktop and the original exports for Windows npm. n8n Cloud cannot use the same local connection. Keep the service local. Do not expose it with a public tunnel.
- **No second confirmation**. Correcting the day invalidates the previous read-back. Choose a new free slot and wait for a new read-back.
- **Privacy**. Use fictional data. An editor may display execution data. The workflow disables saving successful, failed and manual execution data in its settings. Keep localhost private. Start n8n outside the folder containing `.env`. Deactivate the workflow after practice and stop servers you started with Ctrl+C.

## Verification

On the published local workflow, HTTP requests to the same endpoint used by Chrome passed 14 of 15 live turns on the first run. These included changing a day, requiring a fresh read-back, confirming a booking and routing an emergency. The opening-hours request returned a safe fallback and passed on a separate retry. The run used fictional text. It did not test a physical microphone.

An isolated n8n 1.116.2 profile imported both files. The receptionist was activated on a separate n8n test port and the actual Python service on port 51762. All 18 HTTP turns passed in Practice mode. The manual parking test and all 13 rows of the checker also passed through the n8n command-line runner. The test used an isolated profile. This does not verify the live Gemini API, the editor chat interface or your microphone.

[Import workflows](https://docs.n8n.io/workflows/export-import/) · [Production and test webhooks](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.webhook/)

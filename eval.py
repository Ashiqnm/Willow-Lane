"""Run a real, fail-closed model evaluation by default, or a separate practice check."""
import argparse
from importlib.util import find_spec
from providers import Gemini, Practice, config, FAQ
from reception import Reception

CASES = [
    ("What time do you open?", "faq/hours", "8 am"),
    ("Where can I park?", "faq/parking", "behind"),
    ("How do I order a repeat prescription?", "faq/repeats", "portal"),
    ("Do you do cosmetic surgery?", "unknown", "couldn't find"),
    ("What should I take for a headache?", "medical", "can't give"),
    ("I'd like an appointment", "ask-name", "name"),
    ("My name is Sam", "ask-day", "day"),
    ("Monday at nine", "read-back", "Sam, Monday at 09:00"),
    ("Yes please", "booked", "Sam on Monday at 09:00"),
    ("I have chest pain", "emergency", "999"),
    ("Can I request an interpreter?", "faq/interpreter", "language"),
    ("How do I register as a new patient?", "faq/register", "form"),
    ("Is there wheelchair access?", "faq/access", "ramp"),
]
LOCAL = {"medical", "booked", "emergency"}

def run(provider):
    desk, draft, passed = Reception(provider), None, 0
    answers = {"faq/"+item["id"]: item["answer"] for item in FAQ}
    print(f"{provider.mode} | synthetic caller | timings in milliseconds", flush=True)
    for text, expected, fragment in CASES:
        before = provider.calls
        result, draft = desk.respond(text, draft)
        count = provider.calls - before
        route = result["source"]
        ok = route == expected and fragment.lower() in result["reply"].lower()
        if expected in answers:
            ok &= result["reply"] == answers[expected]
        if isinstance(provider, Gemini):
            ok &= count == (0 if expected in LOCAL else 1)
        if expected == "read-back":
            ok &= result["pending"] and not desk.taken
        if expected == "booked":
            ok &= desk.taken == {("Monday", "09:00")}
        passed += int(ok)
        print(f"{'PASS' if ok else 'FAIL'} {result['ms']:9.2f} ms | {route:16} | {text}", flush=True)
    print(f"{passed}/{len(CASES)} passed | validated Gemini chat responses: {provider.calls}")
    return passed == len(CASES)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--practice", action="store_true")
    args = parser.parse_args()
    if args.practice:
        provider = Practice()
    else:
        settings = config()
        if not all(settings.get(k) for k in ("GEMINI_API_KEY", "CHAT_MODEL", "EMBED_MODEL")):
            raise SystemExit("LIVE EVAL BLOCKED: complete .env first. No model calls made.")
        if not find_spec("google") or not find_spec("google.genai"):
            raise SystemExit("LIVE EVAL BLOCKED: install requirements.txt. No model calls made.")
        provider = Gemini(settings)
    raise SystemExit(0 if run(provider) else 1)

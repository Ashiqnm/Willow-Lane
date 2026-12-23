"""Local policy. No network, browser or model code belongs here."""
from dataclasses import dataclass, replace
import re
from threading import Lock
from time import perf_counter

SLOTS = {
    "Monday": ("09:00", "11:00", "14:00"),
    "Tuesday": ("09:00", "10:00", "15:00"),
    "Wednesday": ("10:00", "11:00", "14:00"),
}
DAYS = list(SLOTS) + ["Thursday", "Friday", "Saturday", "Sunday"]
YES = {"yes", "yes please", "yes book it", "yes confirm", "yes that is correct"}
EMERGENCY = re.compile(
    r"\b(chest pains?|pain in (?:my |the |your )?chest|chest hurts|heart attack|"
    r"(?:can ?not|can t|cant) (?:breathe|breath)|not breathing|difficulty breathing|"
    r"struggling to breathe|shortness of breath|stroke|unconscious|severe bleeding|"
    r"bleeding heavily|overdose|anaphylaxis|kill myself|suicidal|emergency)\b"
)
MEDICAL = re.compile(
    r"\b(diagnos\w*|symptoms?|headache\w*|fever|rash|pain|dosage|dose|treatment|"
    r"prescribe|medical advice|what (?:can|should) i take|should i (?:take|stop)|"
    r"can i (?:take|mix)|do i have|am i sick|how (?:do i|to) treat)\b"
)
ADVICE = "I can't give medical advice or diagnose symptoms. Please speak to a qualified healthcare professional."
UNKNOWN = "I couldn't find that in the surgery FAQs. Please ask reception."
FAILURE = "I couldn't reach the service reliably. No booking was made. Please try again or contact reception."
URGENT = "This could be an emergency. In the UK, call 999 now. Do not wait for this demo."

def plain(text):
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()

@dataclass(frozen=True)
class Draft:
    name: str = ""
    day: str = ""
    time: str = ""
    pending: bool = False

    def fields(self):
        return {"name": self.name, "day": self.day, "time": self.time}

def name_ok(name, text):
    # Do not read back a name invented by a model.
    return (bool(re.fullmatch(r"[A-Za-z][A-Za-z'-]{0,24}(?: [A-Za-z][A-Za-z'-]{0,24}){0,2}", name))
            and f" {plain(name)} " in f" {plain(text)} "
            and not set(plain(name).split()).intersection(
                "a an the my me on at for yes no change day time book appointment please cancel monday tuesday wednesday thursday friday saturday sunday".split()))

class Reception:
    def __init__(self, provider):
        self.provider = provider
        self.taken = set()
        self.lock = Lock()

    def free(self):
        with self.lock:
            return {day: [t for t in times if (day, t) not in self.taken]
                    for day, times in SLOTS.items()}

    def respond(self, text, draft=None):
        started = perf_counter()
        answer, source, updated, score = self.route(text, draft)
        return {
            "reply": answer, "source": source, "score": score,
            "ms": round((perf_counter() - started) * 1000, 2),
            "draft": updated.fields() if updated else None,
            "pending": bool(updated and updated.pending),
            "free": self.free(),
        }, updated

    def route(self, text, draft):
        words = plain(text)
        # Order matters. Never send a matched emergency to an AI service.
        if EMERGENCY.search(words):
            return URGENT, "emergency", None, None
        if MEDICAL.search(words):
            return ADVICE, "medical", None, None
        # The browser sends one greeting when it opens. This turn verifies the
        # whole webhook route without using model quota or making a booking.
        if not draft and words in {"hi", "hello", "good morning"}:
            return ("Hello, I’m Willow, the virtual receptionist at Willow Lane Surgery. "
                    "How can I help you today?", "welcome", None, None)
        if words in YES and "?" not in text:
            if draft and draft.pending:
                return self.confirm(draft)
            return "There is no appointment awaiting confirmation.", "no-confirmation", draft, None
        if words in {"no", "no thanks", "no thank you", "cancel", "stop", "start over", "never mind"}:
            return "No booking made. We can start again.", "cancelled", None, None

        # Any interruption invalidates the last read-back.
        if draft:
            draft = replace(draft, pending=False)
            if words in YES:
                return self.prompt(draft)
            if re.search(r"\b(change|switch|different|another|wrong)\b", words):
                if re.search(r"\b(day|date)\b", words):
                    draft = replace(draft, day="")
                if "time" in words:
                    draft = replace(draft, time="")
                if "name" in words:
                    draft = replace(draft, name="")
                if words.endswith(("change the day", "different day", "another day",
                                   "change the time", "change the name")):
                    return self.prompt(draft)
        try:
            result = self.provider.extract(text, draft)
            intent = result["intent"]
            if intent == "medical":
                return ADVICE, "medical", None, None
            if intent == "emergency":
                return URGENT, "emergency", None, None
            if intent == "booking":
                values = {k: result[k].strip() for k in ("name", "day", "time")}
                if values["name"] and not name_ok(values["name"], text):
                    values["name"] = ""
                if values["day"] not in DAYS or values["day"].lower() not in words.split():
                    values["day"] = ""
                if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", values["time"]):
                    values["time"] = ""
                updates = {k: v for k, v in values.items() if v}
                return self.prompt(replace(draft or Draft(), **updates))
            if intent == "greeting":
                return "Hello. I can help with surgery information or a demo appointment.", "welcome", draft, None
            faq, score = self.provider.search(text)
            if faq:
                return faq["answer"], "faq/" + faq["id"], draft, score
            return UNKNOWN, "unknown", draft, score
        except Exception:
            # Service errors can contain request data. Never print or return them.
            return FAILURE, "fallback", draft, None

    def prompt(self, draft):
        slots = self.free()
        days = [d for d, times in slots.items() if times]
        if not days:
            return "There are no free slots. Please contact reception.", "full", None, None
        if not draft.name:
            return "What name should I use for the booking? Please use a made-up name.", "ask-name", draft, None
        if draft.day not in days:
            prefix = "That day isn't available. " if draft.day else ""
            return (prefix + "Which day suits you? I have " + ", ".join(days) + ".",
                    "ask-day", replace(draft, day=""), None)
        times = slots[draft.day]
        if draft.time not in times:
            prefix = "That slot isn't available. " if draft.time else ""
            return (prefix + f"On {draft.day} I have " + ", ".join(times) + ". What time suits you?",
                    "unavailable" if draft.time else "ask-time", replace(draft, time=""), None)
        readback = f"{draft.name}, {draft.day} at {draft.time}. Shall I book this demo appointment? Please say yes or no."
        return readback, "read-back", replace(draft, pending=True), None

    def confirm(self, draft):
        slot = (draft.day, draft.time)
        with self.lock:
            if draft.name and draft.time in SLOTS.get(draft.day, ()) and slot not in self.taken:
                self.taken.add(slot)
                return (f"Demo appointment booked for {draft.name} on {draft.day} at {draft.time}.",
                        "booked", None, None)
        # A second caller may have taken this time since it was read back.
        return self.prompt(replace(draft, pending=False))

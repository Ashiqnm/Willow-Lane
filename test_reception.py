"""No keys, network, or paid services. Run python -m unittest -v."""
import json
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from io import BytesIO

from app import create_app
from eval import CASES
from providers import FAQ, Gemini, Practice, cosine
from reception import Reception, FAILURE

class ReceptionTests(TestCase):
    def setUp(self):
        self.provider = Practice()
        self.desk = Reception(self.provider)
        self.draft = None

    def say(self, text):
        response, self.draft = self.desk.respond(text, self.draft)
        return response

    def prepare(self):
        for text in ("I'd like an appointment", "My name is Sam", "Monday at nine"):
            response = self.say(text)
        self.assertIn("Sam, Monday at 09:00", response["reply"])
        self.assertTrue(response["pending"])
        self.assertFalse(self.desk.taken)

    def test_emergency_before_ai_even_with_pending_booking(self):
        self.prepare()
        spy = self.desk.provider = Mock()
        for text in ("I have CHEST PAIN!", "I can’t breathe", "pain in my chest", "yes I'm unconscious"):
            self.assertIn("999", self.say(text)["reply"])
        self.assertEqual(spy.mock_calls, [])
        self.assertEqual(self.say("yes")["source"], "no-confirmation")
        self.assertFalse(self.desk.taken)

    def test_medical_request_never_gets_treatment(self):
        self.desk.provider = Mock()
        self.assertEqual(self.say("What should I take for a headache?")["source"], "medical")
        self.assertEqual(self.desk.provider.mock_calls, [])

    def test_only_yes_after_readback(self):
        self.assertEqual(self.say("yes")["source"], "no-confirmation")
        self.prepare()
        self.assertEqual(self.say("Yes, please!")["source"], "booked")
        self.assertEqual(self.desk.taken, {("Monday","09:00")})
        self.assertEqual(self.say("yes")["source"], "no-confirmation")

    def test_yes_but_change_day(self):
        self.prepare()
        self.assertEqual(self.say("yes but change the day")["source"], "ask-day")
        self.assertEqual(self.say("yes")["source"], "no-confirmation")
        self.assertFalse(self.desk.taken)
        self.assertIn("Tuesday at 09:00", self.say("Tuesday")["reply"])
        self.assertFalse(self.desk.taken)
        self.assertEqual(self.say("yes")["source"], "booked")
        self.assertEqual(self.desk.taken, {("Tuesday","09:00")})

    def test_ambiguous_yes_and_name(self):
        self.assertEqual(self.say("I want to book for my son")["source"], "ask-name")
        self.prepare()
        self.assertEqual(self.say("yes?")["source"], "read-back")
        self.assertFalse(self.desk.taken)
        self.assertEqual(self.say("yes but no")["source"], "unknown")
        self.assertFalse(self.desk.taken)

    def test_ambiguous_questions_abstain(self):
        for question in ("Is repeat surgery free?", "What do you charge for a cosmetic appointment?",
                         "Where can I park and how do I register?"):
            self.assertEqual(self.say(question)["source"], "unknown")

    def test_home_page(self):
        client = create_app(self.provider).test_client()
        response = client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Practice mode", response.text)
        self.assertIn("SpeechRecognition", response.text)
        self.assertIn("SpeechSynthesisUtterance", response.text)
        self.assertNotIn("GEMINI_API_KEY", response.text)

    def test_explicit_correction_requires_another_yes(self):
        self.prepare()
        self.assertIn("Tuesday", self.say("Yes but change the day to Tuesday")["reply"])
        self.assertFalse(self.desk.taken)
        self.assertEqual(self.say("no")["source"], "cancelled")
        self.assertFalse(self.desk.taken)

    def test_taken_slot_is_not_offered(self):
        self.desk.taken.add(("Monday","09:00"))
        self.say("My name is Sam")
        response = self.say("Monday at nine")
        self.assertEqual(response["source"], "unavailable")
        self.assertNotIn("09:00", response["reply"])
        self.assertNotIn("09:00", response["free"]["Monday"])
        self.assertFalse(response["pending"])

    def test_recheck_on_race(self):
        self.prepare()
        self.desk.taken.add(("Monday","09:00"))
        response = self.say("yes")
        self.assertEqual(response["source"], "unavailable")
        self.assertFalse(response["pending"])

    def test_full_calendar(self):
        for day, times in self.desk.free().items():
            self.desk.taken.update((day,t) for t in times)
        self.assertEqual(self.say("book an appointment")["source"], "full")

    def test_api_failure_clears_pending_and_sanitises(self):
        self.prepare()
        self.desk.provider = Mock()
        self.desk.provider.extract.side_effect = TimeoutError("private error details")
        self.assertEqual(self.say("wait a moment")["reply"], FAILURE)
        self.assertEqual(self.say("yes")["source"], "no-confirmation")
        self.assertFalse(self.desk.taken)

    def test_bad_json_and_embedding_failure(self):
        model = self.desk.provider = Gemini({})
        model._client = Mock()
        model.settings = {"CHAT_MODEL":"test"}
        model._client.models.generate_content.return_value = SimpleNamespace(text='{"intent":"booking"}')
        self.assertEqual(self.say("My name is Sam")["source"], "fallback")
        model._client.models.generate_content.return_value = SimpleNamespace(text=json.dumps({
            "intent":"faq","name":"","day":"","time":"","reply":"UNTRUSTED"}))
        model.embed = Mock(side_effect=ConnectionError())
        self.assertEqual(self.say("Where can I park?")["reply"], FAILURE)

    def test_model_cannot_confirm_or_supply_an_answer(self):
        model = self.desk.provider = Mock()
        model.extract.return_value = dict(intent="booking", name="Sam", day="Monday",
                                          time="09:00", reply="Booked. UNSAFE")
        response = self.say("Sam Monday at nine")
        self.assertEqual(response["source"], "read-back")
        self.assertNotIn("UNSAFE", response["reply"])
        self.assertFalse(self.desk.taken)
        model.extract.return_value["intent"] = "faq"
        model.search.return_value = (FAQ[0], 0.91)
        self.assertEqual(self.say("When do you open?")["reply"], FAQ[0]["answer"])
        self.assertEqual(self.say("yes")["source"], "no-confirmation")

    def test_cosine_and_all_faqs(self):
        self.assertAlmostEqual(cosine([3,4],[6,8]), 1)
        self.assertEqual(cosine([1,0],[0,1]), 0)
        self.assertEqual(cosine([0,0],[0,0]), 0)
        for item in FAQ:
            with self.subTest(item=item["id"]):
                self.assertEqual(self.say(item["question"])["reply"], item["answer"])
        self.assertEqual(self.say("Do you do cosmetic surgery?")["source"], "unknown")

    def test_whole_script_through_flask(self):
        client = create_app(self.provider).test_client()
        for text, source, expected in CASES:
            result = client.post("/api/chat", json={"text":text}).get_json()
            self.assertEqual(result["source"], source)
            self.assertIn(expected.lower(), result["reply"].lower())
            self.assertGreaterEqual(result["ms"], 0)

    def test_docker_desktop_hostname_only_in_n8n_mode(self):
        request = dict(base_url="http://host.docker.internal:51762",
                       json={"text":"Where can I park?", "sessionId":"test-docker"})
        direct = create_app(self.provider).test_client()
        self.assertEqual(direct.post("/api/turn", **request).status_code, 400)
        bridge = create_app(self.provider, use_n8n=True).test_client()
        self.assertEqual(bridge.post("/api/turn", **request).json["source"], "faq/parking")
        request["base_url"] = "http://unrelated.invalid:51762"
        self.assertEqual(bridge.post("/api/turn", **request).status_code, 400)

    def test_opening_routes_greeting_once_and_keeps_conversation(self):
        provider = Practice()
        app = create_app(provider, use_n8n=True)
        browser = app.test_client()
        backend = app.test_client()
        def workflow(req, timeout):
            self.assertEqual(req.full_url,"http://127.0.0.1:5678/webhook/willow-lane-turn")
            body = json.loads(req.data)
            answer = backend.post("/api/turn", base_url="http://host.docker.internal:51762", json=body).json
            return BytesIO(json.dumps({**answer,"output":answer["reply"]}).encode())
        with patch("app.urlopen",side_effect=workflow) as post:
            page = browser.get("/")
            self.assertIn("connectWorkflow();",page.text)
            with patch.object(provider,"extract",side_effect=AssertionError("No model on startup")):
                welcome=browser.post("/api/connect",json={})
                self.assertEqual(welcome.status_code,200)
                self.assertIn("Willow",welcome.json["reply"])
                self.assertEqual(post.call_count,1)
            for text in ["I'd like an appointment", "My name is Sam", "Monday at nine"]:
                result=browser.post("/api/chat",json={"text":text}).json
            self.assertTrue(result["pending"])
            browser.post("/api/connect",json={})
            result=browser.post("/api/chat",json={"text":"Yes please"}).json
            self.assertEqual(result["source"],"booked")
            self.assertEqual(post.call_count,6)

    def test_unpublished_webhook_gives_specific_guidance(self):
        browser=create_app(self.provider,use_n8n=True).test_client()
        with patch("app.urlopen", side_effect=HTTPError("local",404,"Missing",{},None)):
            result=browser.post("/api/connect", json={})
            self.assertEqual(result.status_code,503)
            self.assertIn("Publish Willow Lane",result.json["error"])
            result=browser.post("/api/chat",json={"text":"I have chest pain"})
            self.assertEqual(result.json["source"],"emergency")
            self.assertIn("999",result.json["reply"])

    def test_connect_detects_unreachable_python(self):
        browser=create_app(self.provider,use_n8n=True).test_client()
        payload={"reply":"Missing","output":"Missing","source":"bridge-offline","free":{}}
        with patch("app.urlopen",return_value=BytesIO(json.dumps(payload).encode())):
            result=browser.post("/api/connect", json={})
            self.assertEqual(result.status_code,502)
            self.assertIn("Python URL",result.json["error"])

    def test_separate_callers_and_bad_input(self):
        app = create_app(self.provider)
        a, b = app.test_client(), app.test_client()
        for value in ("", None, 32, "x"*301):
            self.assertEqual(a.post("/api/chat", json={"text":value}).status_code, 400)
        self.assertEqual(a.get("/.env").status_code, 404)
        a.post("/api/chat", json={"text":"My name is Sam"})
        a.post("/api/chat", json={"text":"Monday at nine"})
        self.assertEqual(b.post("/api/chat", json={"text":"yes"}).json["source"], "no-confirmation")
        self.assertEqual(a.post("/api/chat", json={"text":"yes"}).json["source"], "booked")

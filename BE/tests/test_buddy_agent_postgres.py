"""비서냥 agent against the real migrations and the deck scenes: page context, rule agent, model loop, memory, queue order."""
import json
import os
import unittest
from unittest.mock import MagicMock, patch
from uuid import uuid4

from buddy_demo import ACTOR, COLLEAGUE, seed_scenario
from gapzero.buddy.drafts import DraftWriter
from gapzero.buddy.signals import PostgresBuddyReader
from gapzero.buddy.agent.store import RunStore
from gapzero.buddy.agent.queue import QueueOrderer
from test_ai_assist import CONFIG
import test_framework_repository as pg

INTERNAL = ("10.0.3.15", "chibbo-prod-db", "web-sg", "육은서", "치뽀")


class ScriptedModel:
    """Plays the model: each call pops the next scripted output; payloads are kept for inspection."""

    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.payloads = []

    def generate_structured(self, settings, *, instructions, payload, schema, name):
        self.payloads.append((name, payload))
        output = self.outputs.pop(0)
        return output(payload) if callable(output) else output


def tool(name, **args):
    return {"plan": ["화면 읽기", "가이드라인 찾기", "답하기"], "action": {"kind": "tool", "tool": name, "args": json.dumps(args, ensure_ascii=False),
                                                                    "answer": "", "cite": [], "proposals": [], "next": [], "terms": []}}


def answer(text, cite=(), proposals=(), next_=(), terms=()):
    return {"plan": [], "action": {"kind": "answer", "tool": "", "args": "", "answer": text, "cite": list(cite),
                                   "proposals": list(proposals), "next": list(next_), "terms": list(terms)}}


@unittest.skipUnless(pg.ADMIN_DSN, "Set FRAMEWORK_TEST_ADMIN_DSN for disposable local PostgreSQL")
class BuddyAgentPostgresTest(unittest.TestCase):
    def setUp(self):
        self.fixture = pg.PostgresCatalogTest(); self.fixture.setUp(); self.addCleanup(self.fixture.doCleanups)
        from gapzero import db
        env = patch.dict(os.environ, {"DATABASE_URL": self.fixture.dsn}); env.start(); self.addCleanup(env.stop)
        db._connection_kwargs.cache_clear(); self.addCleanup(db._connection_kwargs.cache_clear)
        self.scene = seed_scenario(self.fixture.factory)
        self.instance = self.scene["instance_id"]
        self.controls = self.scene["controls"]
        self.principal = {"actor_id": ACTOR, "roles": [], "instance_ids": [self.instance], "instance_roles": {}}
        self.fixture.app.config.update(
            PRINCIPAL_RESOLVER=lambda _: self.principal, BUDDY_READER=PostgresBuddyReader(self.fixture.factory),
            BUDDY_DRAFTS=DraftWriter(self.fixture.factory), BUDDY_PREFETCH="off", BUDDY_AGENT_INLINE=True,
            BUDDY_AGENT_STORE=RunStore(self.fixture.factory), BUDDY_ORG_TERMS=lambda _p: ["치뽀 채용관리 플랫폼(가상)", "육은서", "김동료"])
        self.client = self.fixture.client

    def post(self, path, body):
        return self.client.post("/api/v1" + path, json=body, headers={"Origin": "https://gapzero.test"})

    def run_agent(self, question, context=None, **extra):
        started = self.post("/buddy/agent/runs", {"question": question, "context": context or {"page": "overview"}, **extra})
        self.assertEqual(started.status_code, 202, started.json)
        run = self.client.get(f"/api/v1/buddy/agent/runs/{started.json['run_id']}")
        self.assertEqual(run.status_code, 200, run.json)
        self.assertEqual(run.json["status"], "done", run.json)
        return run.json

    def enable_ai(self, model):
        usage = MagicMock()
        self.fixture.app.config.update(CONFIG, AI_PROVIDER_ADAPTER=model, AI_USAGE_STORE=usage)
        return usage

    def test_page_context_knows_unstable_sources_expiring_evidence_and_overdue_work(self):
        internal = self.post("/buddy/page-context", {"context": {"page": "internal_management"}}).json
        unstable = {item["source"]: item for item in internal["records"]["unstable_sources"]}
        self.assertIn("NetBox network baseline", unstable)
        self.assertIn("config_missing", [problem["cause"] for problem in unstable["NetBox network baseline"]["problems"]])
        self.assertIn("NETBOX_API_URL", unstable["NetBox network baseline"]["setup_keys"])
        self.assertTrue(any(fact["text"].startswith("네트워크 자산 대장의 승인 기준선(NetBox): 접속 설정이 비어") and "NetBox 접속 주소" in fact["text"] for fact in internal["facts"]), internal["facts"])
        self.assertIn("지금 연결이 불안정한 증적 알려줘", internal["suggestions"])
        with self.fixture.factory() as db:
            picked = db.execute("""SELECT a.id, a.title FROM evidence.evidence_assets a
                                   JOIN evidence.control_evidence_links l ON l.evidence_asset_id = a.id AND l.unlinked_at IS NULL
                                   WHERE a.owner_instance_id = %s ORDER BY a.id LIMIT 1""", (self.instance,)).fetchone()
        chosen = self.post("/buddy/page-context", {"context": {"page": "internal_management", "evidence_id": picked[0]}}).json
        self.assertTrue(chosen["facts"][0]["text"].startswith(f"고른 증적 · '{picked[1]}'"), chosen["facts"][0])
        self.assertGreaterEqual(chosen["records"]["selected"]["controls"], 1)
        source = self.post("/buddy/page-context", {"context": {"page": "internal_management", "title": "NetBox network baseline"}}).json
        self.assertTrue(source["facts"][0]["text"].startswith("고른 원천 · 네트워크 자산 대장의 승인 기준선(NetBox): 접속 설정이 비어"), source["facts"][0])
        with self.fixture.factory() as db:
            stable = db.execute("""SELECT src.source FROM testing.live_verification_snapshot_sources src
                                   WHERE src.source <> 'NetBox network baseline' ORDER BY src.source LIMIT 1""").fetchone()
        if stable:
            calm = self.post("/buddy/page-context", {"context": {"page": "internal_management", "title": stable[0]}}).json
            self.assertTrue(calm["facts"][0]["text"].startswith("고른 원천 · ") and "제때 잘 되고" in calm["facts"][0]["text"], calm["facts"][0])
        evidence = self.post("/buddy/page-context", {"context": {"page": "evidence"}}).json
        self.assertTrue(evidence["records"]["expiring"])
        improvements = self.post("/buddy/page-context", {"context": {"page": "improvements"}}).json
        self.assertIn("IAM-C-03", [row["control"] for row in improvements["records"]["overdue"]])
        control = self.post("/buddy/page-context", {"context": {"page": "control", "instance_control_id": self.controls["SNS-C-01"]}}).json
        self.assertEqual(control["records"]["guide"]["control_key"], "SNS-C-01")
        self.assertTrue(any(source["url"].startswith("https://docs.whs4-gapzer0.kro.kr/controls/") for source in control["sources"]))
        catalog = self.post("/buddy/page-context", {"context": {"page": "catalog_control", "control_key": "iam-c-03"}}).json
        self.assertTrue(catalog["records"]["guideline"]["implementation"])
        junk = self.post("/buddy/page-context", {"context": {"page": "../etc", "instance_control_id": "1 OR 1=1"}}).json
        self.assertEqual(junk["page"], "other")
        self.principal["instance_ids"] = []
        self.assertEqual(self.post("/buddy/page-context", {"context": {"page": "internal_management"}}).json["records"]["unstable_sources"], [])

    def test_rule_agent_plans_reads_and_answers_without_a_model(self):
        run = self.run_agent("이 화면에서 연결이 불안정한 거 알려줘", {"page": "internal_management"})
        self.assertEqual((run["mode"], run["answer"]["mode"]), ("rules", "rules"))
        kinds = [step["kind"] for step in run["steps"]]
        self.assertEqual((kinds[0], kinds[-1]), ("plan", "answer"))
        tools = [step["tool"] for step in run["steps"] if step["kind"] == "tool"]
        self.assertEqual(tools[:2], ["page_context", "connection_health"])
        text = run["answer"]["text"]
        self.assertTrue(text.startswith("자동 확인에 쓰는 연결"), text)
        self.assertIn("네트워크 자산 대장의 승인 기준선(NetBox): 접속 설정이 비어", text)
        self.assertIn("할 일\n1. 네트워크 자산 대장의 승인 기준선: NetBox 접속 주소·접속 토큰", text)
        self.assertIn("(NETBOX_API_URL, NETBOX_API_TOKEN", text)  # the exact names only in parentheses, after the plain words
        self.assertNotIn("연동 설정 없음 4", text)
        terms = {term["id"] for term in run["answer"]["terms"]}
        self.assertIn("set:NETBOX_API_URL", terms)
        self.assertTrue(terms & {"sys:netbox", "sys:security-group", "sys:nacl", "sys:greenbone"}, terms)
        control = self.run_agent("IAM-C-03 왜 실패했어?")
        self.assertIn("control_guide", [step["tool"] for step in control["steps"]])
        self.assertTrue(control["answer"]["text"].startswith("IAM-C-03"))
        self.assertTrue(any(source.get("href", "").startswith("/control-items/") for source in control["answer"]["citations"]))
        terms = self.run_agent("Control Class가 뭐야?")
        self.assertTrue(any(source.get("url", "").startswith("https://docs.whs4-gapzer0.kro.kr/terms/") for source in terms["answer"]["citations"]))

    def test_rule_agent_prepares_the_requested_draft_and_nothing_changes(self):
        with self.fixture.factory() as db:
            before = db.execute("SELECT count(*) FROM workflow.exceptions").fetchone()[0]
        run = self.run_agent("이거 예외로 넘기는 초안 만들어줘", {"page": "control", "instance_control_id": self.controls["CON-C-02"]})
        proposals = run["answer"]["proposals"]
        self.assertEqual([proposal["kind"] for proposal in proposals], ["exception_from_alert"])
        self.assertTrue(proposals[0]["requires_approval"])
        with self.fixture.factory() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM workflow.exceptions").fetchone()[0], before)

    def test_model_loop_sees_only_tokens_and_cites_what_it_read(self):
        def final(payload):
            observation = payload["observations"][-1]
            self.assertTrue(observation["sources"])
            text = json.dumps(payload, ensure_ascii=False)
            self.assertIn("⟦HOST1⟧", text)
            self.assertIn("⟦IP1⟧", text)
            return answer("⟦HOST1⟧(⟦IP1⟧)의 WebLogic부터 벤더 패치를 적용해요. 가이드라인의 취약점 조치 단계를 따라요.",
                          cite=[observation["sources"][0]["id"]], next_=["재시험은 언제 해?"])
        model = ScriptedModel([tool("page_context"), tool("control_guide", control_key="TVM-C-01"),
                               tool("guideline_search", query="취약점 조치", control_key="TVM-C-01"), final])
        usage = self.enable_ai(model)
        run = self.run_agent("이 통제 어떻게 고쳐?", {"page": "control", "instance_control_id": self.controls["TVM-C-01"]})
        self.assertEqual(run["mode"], "llm")
        self.assertEqual([step["kind"] for step in run["steps"]], ["plan", "tool", "tool", "tool", "answer"])
        self.assertEqual(run["steps"][0]["plan"], ["화면 읽기", "가이드라인 찾기", "답하기"])
        sent = json.dumps([payload for _name, payload in model.payloads], ensure_ascii=False)
        for value in INTERNAL:
            self.assertNotIn(value, sent)
        self.assertTrue(run["answer"]["text"].startswith("chibbo-prod-db(10.0.3.15)의 WebLogic"), run["answer"])  # real names only on screen
        self.assertTrue(run["answer"]["citations"][0]["url"].startswith("https://docs.whs4-gapzer0.kro.kr/controls/"))
        self.assertEqual(run["answer"]["follow_ups"], ["재시험은 언제 해?"])
        self.assertEqual(usage.reserve.call_args.args[2], "buddy_agent")
        self.assertEqual(usage.finish.call_args.args[2], "complete")

    def test_unsupported_numbers_verdicts_or_links_fall_back_to_rules(self):
        for bad in ("SNS-C-01은 이제 적합합니다.", "보안 그룹 1234개를 지워요.", "https://example.com 을 참고해요.", "⟦HOST9⟧를 지워요."):
            model = ScriptedModel([tool("page_context"), answer(bad)])
            self.enable_ai(model)
            run = self.run_agent("이 통제 어떻게 고쳐?", {"page": "control", "instance_control_id": self.controls["SNS-C-01"]})
            self.assertEqual(run["answer"]["mode"], "rules", bad)
            self.assertIn("규칙으로", run["answer"]["note"])
            self.assertNotIn(bad, run["answer"]["text"])

    def test_memory_carries_the_conversation_and_runs_are_private(self):
        model = ScriptedModel([answer("IAM-C-03은 퇴직자 계정 회수가 핵심이에요."), answer("앞서 말한 IAM-C-03 기준으로 정리했어요.")])
        self.enable_ai(model)
        first = self.run_agent("퇴사자 계정 통제가 뭐야?")
        second = self.run_agent("아까 그거 다시 알려줘")
        self.assertEqual(first["thread_id"], second["thread_id"])
        memory = model.payloads[1][1]["memory"]
        self.assertEqual([item["role"] for item in memory], ["person", "agent"])
        thread = self.client.get("/api/v1/buddy/agent/thread").json
        self.assertEqual([run["question"] for run in thread["runs"]], ["퇴사자 계정 통제가 뭐야?", "아까 그거 다시 알려줘"])
        fresh = self.post("/buddy/agent/thread", {})
        self.assertEqual(fresh.status_code, 201)
        self.assertNotEqual(fresh.json["thread_id"], first["thread_id"])
        self.fixture.app.config["PRINCIPAL_RESOLVER"] = lambda _: {**self.principal, "actor_id": COLLEAGUE}
        self.assertEqual(self.client.get(f"/api/v1/buddy/agent/runs/{first['run_id']}").status_code, 404)

    def test_one_run_at_a_time(self):
        store = RunStore(self.fixture.factory)
        thread = store.new_thread(ACTOR)
        store.create_run("run_" + "a" * 20, thread, ACTOR, "진행 중", {"page": "other"}, "llm")
        busy = self.post("/buddy/agent/runs", {"question": "또 물어봐요"})
        self.assertEqual(busy.status_code, 409)
        self.assertEqual(self.post("/buddy/agent/runs", {"question": ""}).status_code, 422)

    def test_queue_order_by_model_is_validated_cached_and_falls_back(self):
        feed = self.client.get("/api/v1/buddy/feed").json
        ids = [item["id"] for item in feed["items"]]

        def reorder(payload):
            refs = [item["ref"] for item in payload["items"]]
            self.assertNotIn("육은서", json.dumps(payload, ensure_ascii=False))
            kinds = {item["ref"]: item["kind"] for item in payload["items"]}
            # Move the KEV failure (rule rank 3) above the retest due soon (rank 2); overdue work stays where it is.
            moved = refs[:1] + [refs[2], refs[1]] + refs[3:]
            self.assertFalse(kinds[refs[1]].endswith("overdue"))
            third = payload["items"][2]
            return {"order": [{"ref": ref, "why": "먼저 처리하면 막힌 일이 풀려요"} for ref in moved],
                    "first": {"ref": refs[2], "action": third["actions"][0], "why": "실제 악용 취약점이라 지금 시작하는 게 좋아요"}}
        model = ScriptedModel([reorder])
        self.enable_ai(model)
        ordered = self.post("/buddy/queue/order", {"scope": "mine"}).json
        self.assertEqual(ordered["source"], "ai")
        self.assertEqual([item["id"] for item in ordered["order"]], ids[:1] + [ids[2], ids[1]] + ids[3:])
        self.assertEqual([item["rule_rank"] for item in ordered["order"][:3]], [1, 3, 2])
        self.assertEqual(ordered["first"]["id"], ids[2])
        again = self.post("/buddy/queue/order", {"scope": "mine"}).json
        self.assertEqual(again, ordered)
        self.assertEqual(len(model.payloads), 1)  # cached per fingerprint
        with self.fixture.factory() as db:
            db.execute("DELETE FROM buddy.queue_orders")
        refs = [f"t{index}" for index in range(1, len(ids) + 1)]
        for bad in ({"order": [{"ref": "t1", "why": "123건이라 급해요"}], "first": {"ref": "t1", "action": "open", "why": "급해요"}},
                    {"order": [{"ref": ref, "why": "급해요"} for ref in reversed(refs)], "first": {"ref": "t1", "action": "open", "why": "급해요"}},
                    {"order": [{"ref": ref, "why": "급해요"} for ref in refs[1:2] + refs[:1] + refs[2:]], "first": {"ref": "t1", "action": "open", "why": "급해요"}}):
            self.enable_ai(ScriptedModel([bad]))
            fallback = self.post("/buddy/queue/order", {"scope": "mine"}).json
            self.assertEqual(fallback["source"], "rules")
            self.assertEqual([item["id"] for item in fallback["order"]], ids)
        self.fixture.app.config["AI_ENABLED"] = False
        self.assertEqual(self.post("/buddy/queue/order", {"scope": "mine"}).json["source"], "rules")

    def test_model_gets_a_glossary_and_only_its_terms_reach_the_screen(self):
        def final(payload):
            ids = {entry["id"]: entry for entry in payload["glossary"]}
            self.assertIn("set:NETBOX_API_URL", ids)
            self.assertIn("sys:netbox", ids)
            self.assertTrue(ids["sys:netbox"]["plain"])
            self.assertNotIn("url", ids["sys:netbox"])  # no links go to the model
            health = payload["observations"][-1]["result"]["unstable_sources"][0]
            self.assertEqual(health["plain_name"], "네트워크 자산 대장의 승인 기준선(NetBox)")  # plain fields lead
            return answer("네트워크 자산 대장(NetBox, 회사 네트워크와 서버 목록을 적어 두는 대장)과 아직 연결되지 않았어요.\n할 일\n"
                          "1. NetBox 접속 주소와 접속 토큰(NETBOX_API_URL, NETBOX_API_TOKEN)을 연동 설정 화면에서 채워요.",
                          terms=["sys:netbox", "set:NETBOX_API_URL", "made:up"])
        self.enable_ai(ScriptedModel([tool("connection_health"), final]))
        run = self.run_agent("연결 불안정한 거 알려줘", {"page": "internal_management"})
        self.assertEqual(run["answer"]["mode"], "llm", run["answer"])
        self.assertEqual([term["id"] for term in run["answer"]["terms"]], ["sys:netbox", "set:NETBOX_API_URL"])
        self.assertTrue(run["answer"]["terms"][1]["plain"].startswith("NetBox 접속 주소:"))

    def test_local_demo_planner_runs_the_whole_agent_path(self):
        from buddy_stub_ai import DemoAgentModel
        model = DemoAgentModel()
        self.enable_ai(model)
        run = self.run_agent("지금 연결이 불안정한 증적 알려줘", {"page": "internal_management"})
        self.assertEqual(run["answer"]["mode"], "llm", run["answer"])
        self.assertTrue(run["steps"][0]["label"].startswith("계획: 데모 플래너"))
        self.assertIn("connection_health", [step["tool"] for step in run["steps"]])
        text = run["answer"]["text"]
        self.assertIn("네트워크 자산 대장의 승인 기준선(NetBox): 접속 설정이 비어", text)
        self.assertIn("할 일\n1. ", text)
        self.assertIn("(NETBOX_API_URL", text)
        self.assertNotIn("NetBox network baseline", text)
        terms = [term["id"] for term in run["answer"]["terms"]]
        self.assertTrue({"set:NETBOX_API_URL", "sys:netbox"} <= set(terms), terms)
        self.assertTrue(all(term["plain"] for term in run["answer"]["terms"]))
        self.assertTrue(run["answer"]["citations"])
        for internal in INTERNAL:
            self.assertNotIn(internal, json.dumps([step for step in run["steps"] if step["kind"] == "plan"], ensure_ascii=False))
        guide = self.run_agent("IAM-C-03 가이드라인 기준 증적은 뭐야?", {"page": "overview"})
        self.assertEqual(guide["answer"]["mode"], "llm", guide["answer"])
        self.assertIn("guideline_search", [step["tool"] for step in guide["steps"]])
        self.assertTrue(any(source.get("url", "").startswith("https://docs.whs4-gapzer0.kro.kr/") for source in guide["answer"]["citations"]))
        with self.fixture.factory() as db:
            before = db.execute("SELECT count(*) FROM workflow.exceptions").fetchone()[0]
        draft = self.run_agent("CON-C-02 예외 초안 만들어줘", {"page": "control", "instance_control_id": self.controls["CON-C-02"]})
        self.assertIn("prepare_draft", [step["tool"] for step in draft["steps"]])
        self.assertEqual([proposal["kind"] for proposal in draft["answer"]["proposals"]], ["exception_from_alert"])
        with self.fixture.factory() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM workflow.exceptions").fetchone()[0], before)
        ordered = self.post("/buddy/queue/order", {"scope": "mine"}).json
        self.assertEqual(ordered["source"], "ai", ordered)
        self.assertIsNotNone(ordered["first"])


if __name__ == "__main__":
    unittest.main()

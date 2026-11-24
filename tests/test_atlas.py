import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

_TEST_DB = REPO_ROOT / "tests" / "_atlas_unit.sqlite"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"

from app.atlas.motifs import match_starter_question, run_motif  # noqa: E402
from app.atlas.pack import load_pack, motif_ids, schema_prompt_fragment, starter_chips  # noqa: E402
from app.atlas.store import list_tables, refresh_duckdb  # noqa: E402
from app.atlas.text2cypher import ask, validate_cypher  # noqa: E402
from app.services.job_runner import SUPPORTED_JOB_TYPES, validate_job_parameters  # noqa: E402


class AtlasPackTests(unittest.TestCase):
    def test_auto_v0_loads(self):
        pack = load_pack("auto_v0")
        self.assertEqual(pack["pack_id"], "auto_v0")
        self.assertIn("Person", pack["entities"])
        self.assertIn("OWNS", pack["edges"])
        self.assertEqual(motif_ids(), ["replacement_cycle", "stock_match", "finance_ready"])

    def test_schema_prompt_is_read_only(self):
        fragment = schema_prompt_fragment()
        self.assertIn("Person", fragment)
        self.assertIn("MATCH only", fragment)

    def test_starter_chips(self):
        chips = starter_chips()
        self.assertEqual(len(chips), 3)
        self.assertTrue(all(c.get("starter") for c in chips))


class AtlasStoreAndMotifTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = self.tmp.name
        self.user_id = 4242

    def tearDown(self):
        self.tmp.cleanup()

    def test_refresh_builds_graph_tables(self):
        result = refresh_duckdb(self.user_id, use_synthetic=True, base=self.base)
        self.assertGreater(result["node_count"], 0)
        self.assertGreater(result["edge_count"], 0)
        tables = list_tables(self.user_id, base=self.base)
        for name in ("person", "vehicle", "atlas_nodes", "atlas_edges"):
            self.assertIn(name, tables)

    def test_replacement_cycle_finds_arjun_not_no_consent(self):
        refresh_duckdb(self.user_id, use_synthetic=True, base=self.base)
        payload = run_motif(self.user_id, "replacement_cycle", base=self.base)
        people = {lead["person_id"] for lead in payload["leads"]}
        self.assertIn("person_arjun", people)
        self.assertNotIn("person_no_consent", people)
        self.assertTrue(payload["leads"][0]["why_sentence"])
        self.assertIn("OWNS", payload["cypher"])

    def test_stock_match_and_finance(self):
        refresh_duckdb(self.user_id, use_synthetic=True, base=self.base)
        stock = run_motif(self.user_id, "stock_match", base=self.base)
        self.assertIn("person_arjun", {l["person_id"] for l in stock["leads"]})
        finance = run_motif(self.user_id, "finance_ready", base=self.base)
        self.assertIn("person_meera", {l["person_id"] for l in finance["leads"]})
        self.assertNotIn("person_ravi", {l["person_id"] for l in finance["leads"]})

    def test_ask_starter_returns_leads(self):
        refresh_duckdb(self.user_id, use_synthetic=True, base=self.base)
        starter = starter_chips()[0]["starter"]
        answer = ask(self.user_id, starter, base=self.base)
        self.assertEqual(answer["status"], "ok")
        self.assertEqual(answer["mode"], "motif")
        self.assertGreater(answer["lead_count"], 0)

    def test_ask_unknown_without_llm_asks_rephrase(self):
        refresh_duckdb(self.user_id, use_synthetic=True, base=self.base)
        answer = ask(self.user_id, "Show me fraud rings across dealers", base=self.base)
        self.assertEqual(answer["status"], "rephrase")
        self.assertTrue(answer["starters"])


class AtlasValidationTests(unittest.TestCase):
    def test_rejects_writes(self):
        err = validate_cypher("CREATE (p:Person {id: 'x'})")
        self.assertIsNotNone(err)

    def test_rejects_unknown_label(self):
        err = validate_cypher("MATCH (p:Alien)-[:OWNS]->(v:Vehicle) RETURN p")
        self.assertIsNotNone(err)

    def test_accepts_known_match(self):
        err = validate_cypher(
            "MATCH (p:Person)-[:OWNS]->(v:Vehicle) WHERE v.age_years >= 5 RETURN p.id"
        )
        self.assertIsNone(err)

    def test_job_type_supported(self):
        self.assertIn("atlas_refresh", SUPPORTED_JOB_TYPES)
        validate_job_parameters("atlas_refresh", {"use_synthetic": True})

    def test_match_starter(self):
        self.assertEqual(
            match_starter_question("Who owns an aging bike and recently looked at a newer model?"),
            "replacement_cycle",
        )


if __name__ == "__main__":
    unittest.main()

import json
import sys
import unittest
from pathlib import Path

AGENT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = AGENT_ROOT / ".ai" / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import doc_linter


class TestPhase0Registry(unittest.TestCase):
    def test_registry_and_all_project_doc_paths_exist(self):
        registry_path = AGENT_ROOT / ".ai" / "registry.json"
        errors = doc_linter.lint_registry(registry_path, check_skills=False, check_scripts=False)
        self.assertEqual(errors, [], f"Registry lint errors: {errors}")

    def test_exact_12_skills_and_13_scripts_declared(self):
        data = json.loads((AGENT_ROOT / ".ai" / "registry.json").read_text(encoding="utf-8"))
        self.assertEqual(len(data["skills"]), 12)
        self.assertEqual(len(data["canonical_scripts"]), 13)

    def test_agents_md_stays_compact(self):
        agents_md = AGENT_ROOT / ".ai" / "AGENTS.md"
        self.assertTrue(agents_md.exists())
        lines = agents_md.read_text(encoding="utf-8").splitlines()
        self.assertLessEqual(len(lines), 100, "AGENTS.md must stay under 100 lines")

    def test_repos_and_manifest_template_valid_json(self):
        for rel in [".ai/repos.json", ".ai/manifest.template.json"]:
            p = AGENT_ROOT / rel
            self.assertTrue(p.exists(), f"Missing {rel}")
            json.loads(p.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

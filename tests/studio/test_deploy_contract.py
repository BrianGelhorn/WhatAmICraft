import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class DeployContractTest(unittest.TestCase):
    def test_workflow_deploys_main_on_self_hosted_runner(self):
        workflow = (ROOT / ".github/workflows/deploy-production.yml").read_text(encoding="utf-8")
        self.assertIn("branches:\n      - main", workflow)
        self.assertIn("runs-on: [self-hosted, linux, x64]", workflow)
        self.assertIn("Verify latest main", workflow)
        self.assertIn("whatamicraft-production", workflow)
        self.assertIn("bash deploy/deploy-production.sh", workflow)
        self.assertIn("/home/brian/WhatAmICraft", workflow)

    def test_script_is_fail_closed_and_restarts_studio_before_telegram(self):
        script = (ROOT / "deploy/deploy-production.sh").read_text(encoding="utf-8")
        self.assertIn("Production checkout has local changes", script)
        self.assertIn("import cairo, numpy", script)
        self.assertIn("write_units", script)
        self.assertIn("rollback", script)
        self.assertIn("restart_studio", script)
        self.assertIn("restart_telegram", script)
        self.assertIn("http://127.0.0.1:8767/hello", script)
        self.assertLess(script.index("if ! restart_studio"), script.index("if ! restart_telegram"))
        self.assertIn("Production deployed: $DEPLOY_SHA", script)


if __name__ == "__main__":
    unittest.main()

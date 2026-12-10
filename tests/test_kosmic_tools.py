import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from kosmic_tools import cli
from kosmic_tools.config import get_dotted, load_global_config, save_global_config, set_dotted
from kosmic_tools.init_cmd import run_init


class TestKosmicTools(unittest.TestCase):
    def test_global_config_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}):
                cfg = load_global_config()
                set_dotted(cfg, "repos.kosmic_core", "/opt/kosmic-core")
                save_global_config(cfg)
                reloaded = load_global_config()
                self.assertEqual(get_dotted(reloaded, "repos.kosmic_core"), "/opt/kosmic-core")

    def test_init_scaffolds_research_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "abelian_study"
            run_init(
                str(proj),
                non_interactive=True,
                name="Abelian Study",
                author="Amir",
                template="scalar-3d",
                init_git=False,
                with_env=False,
            )
            self.assertTrue((proj / "kosmic.json").is_file())
            self.assertTrue((proj / "simulations/model.py").is_file())
            self.assertTrue((proj / "analysis/measurements.py").is_file())
            self.assertTrue((proj / ".gitignore").is_file())
            cfg = json.loads((proj / "kosmic.json").read_text(encoding="utf-8"))
            self.assertEqual(cfg["project"]["name"], "Abelian Study")
            self.assertEqual(cfg["simulation"]["dimension"], 3)

    def test_cli_doctor_and_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": tmp}):
                self.assertEqual(cli.main(["config", "set", "toolchain.cxx", "g++"]), 0)
                self.assertEqual(cli.main(["config", "show"]), 0)
                self.assertEqual(cli.main(["doctor"]), 0)


if __name__ == "__main__":
    unittest.main()

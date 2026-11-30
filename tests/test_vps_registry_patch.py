"""Prüft den vorbereiteten (NICHT eingespielten) VPS-Patch: Skript-Syntax, Patch passt auf das Original-Skript und
der Registry-Wächter erkennt gute und schlechte Registry-Änderungen. Der VPS selbst wird nie berührt."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.test_pipeline_simulation import Sandbox, build_template, FAKE_ID, read_json, write_json  # noqa: E402

SCRIPT = ROOT / "docs/vps/ddf_auto_add.proposed.sh"


def guard_code():
    text = SCRIPT.read_text(encoding="utf-8")
    m = re.search(r"<<'PYREG' \|\| fail[^\n]*\n(.*?)\nPYREG", text, re.S)
    return m.group(1)


class VpsRegistryPatch(unittest.TestCase):
    def test_script_syntax_and_seven_files(self):
        self.assertEqual(subprocess.run(["bash", "-n", str(SCRIPT)]).returncode, 0)
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("scripts/importers/asin_import_template.json", text)
        self.assertIn('-eq 7', text)
        self.assertIn("sync_registry_all.py --write", text)
        # Der Pinterest-Teil des Skripts bleibt unverändert
        for keep in ("add_overlay.py", "gen_scene_photo.py", "make_pin_scene.py", "kohne qeydler qaytarildi",
                     "git push -q origin HEAD:main"):
            self.assertIn(keep, text)

    def test_guard_accepts_only_the_new_record(self):
        tmp = Path(tempfile.mkdtemp(prefix="ddf-vps-"))
        try:
            tpl = tmp / "t"
            tpl.mkdir()
            build_template(tpl)
            sb = Sandbox(tpl, tmp)
            sb.add_fake_product()
            reg = sb.root / "scripts/importers/asin_import_template.json"
            shutil.copyfile(str(reg), "/tmp/_old_registry.json")
            run = subprocess.run([sys.executable, "scripts/amazon/sync_registry_all.py", "--write"], cwd=str(sb.root),
                                 capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            code = guard_code()
            ok = subprocess.run([sys.executable, "-c", code, FAKE_ID], cwd=str(sb.root), capture_output=True, text=True)
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            # Schlechter Fall: ein alter Eintrag wurde verändert
            data = read_json(reg)
            data[0]["verified_asin"] = "B0CHANGED9"
            write_json(reg, data)
            bad = subprocess.run([sys.executable, "-c", code, FAKE_ID], cwd=str(sb.root), capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)
            self.assertIn("deyisen registry yazilari", bad.stderr + bad.stdout)
            # Schlechter Fall: ein alter Eintrag fehlt
            write_json(reg, data[1:])
            gone = subprocess.run([sys.executable, "-c", code, FAKE_ID], cwd=str(sb.root), capture_output=True, text=True)
            self.assertNotEqual(gone.returncode, 0)
        finally:
            shutil.rmtree(str(tmp), ignore_errors=True)


if __name__ == "__main__":
    unittest.main()

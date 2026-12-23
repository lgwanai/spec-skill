from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


INITIALIZER = Path(__file__).resolve().parents[1] / "scripts" / "init_project.py"
VALIDATOR = INITIALIZER.with_name("validate_project.py")


class DeliveryInitializationTest(unittest.TestCase):
    def initialize(self, project, *args):
        return subprocess.run([sys.executable, str(INITIALIZER), "Example", str(project), *args],
                              capture_output=True, text=True)

    def test_confirmation_and_delivery_details_are_required_before_writes(self):
        with TemporaryDirectory() as directory:
            project = Path(directory) / "project"
            for args in ((), ("--confirm-delivery",),
                         ("--deliverable", "Skill", "--entry-point", "Existing assistant"),
                         ("--deliverable", "Skill", "--entry-point", " ", "--confirm-delivery")):
                with self.subTest(args=args):
                    result = self.initialize(project, *args)
                    self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                    self.assertFalse(project.exists())

    def test_confirmed_forms_record_real_entry_without_scaffolding_an_app(self):
        with TemporaryDirectory() as directory:
            for form, entry in (("Skill", "Existing assistant chat"), ("MCP server", "Inventory agent's MCP client"),
                                ("Agent", "Queued reconciliation job"), ("Web app", "Operator workstation URL")):
                with self.subTest(form=form):
                    project = Path(directory) / form
                    result = self.initialize(project, "--deliverable", form, "--entry-point", entry,
                                             "--confirm-delivery")
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    spec = (project / ".planning" / "PROJECT.md").read_text(encoding="utf-8")
                    self.assertIn(f"**Deliverable form(s)**: {form}", spec)
                    self.assertIn(f"**Caller and public entry point**: {entry}", spec)
                    self.assertEqual({path.name for path in project.iterdir()}, {".planning", "README.md"})
                    self.assertEqual(list((project / ".planning" / "phases").iterdir()), [])

    def test_initialization_preserves_existing_readme(self):
        with TemporaryDirectory() as directory:
            project = Path(directory)
            readme = project / "README.md"
            readme.write_text("# Existing documentation\n", encoding="utf-8")
            result = self.initialize(project, "--deliverable", "Skill", "--entry-point", "Existing assistant",
                                     "--confirm-delivery")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(readme.read_text(encoding="utf-8"), "# Existing documentation\n")

    def test_freshly_initialized_project_validates_without_a_placeholder_phase(self):
        with TemporaryDirectory() as directory:
            project = Path(directory)
            result = self.initialize(project, "--deliverable", "MCP server", "--entry-point", "An MCP client",
                                     "--confirm-delivery")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            result = subprocess.run([sys.executable, str(VALIDATOR), str(project)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(list((project / ".planning" / "phases").iterdir()), [])


if __name__ == "__main__":
    unittest.main()

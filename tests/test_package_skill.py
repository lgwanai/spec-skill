from contextlib import redirect_stdout
import io
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from scripts.package_skill import SkillPackager


ROOT = Path(__file__).resolve().parents[1]


class PackageSkillTest(unittest.TestCase):
    def test_zip_contains_runtime_guidance_and_can_initialize_after_extraction(self):
        with TemporaryDirectory() as directory, redirect_stdout(io.StringIO()):
            temporary = Path(directory)
            packager = SkillPackager(str(ROOT))
            packager.zip_path = temporary / "spec-skill.zip"
            self.assertTrue(packager.validate_skill_structure())
            files = packager.collect_files()
            self.assertTrue(files)
            self.assertTrue(packager.create_zip_package(files))

            extracted = temporary / ".agents" / "skills" / "spec-skill"
            with ZipFile(packager.zip_path) as archive:
                self.assertIsNone(archive.testzip())
                archive.extractall(extracted)
            for name in ("SKILL.md", "README.md", "references/usage-faq.md", "references/skill-delivery.md",
                         "templates/task-review.json", "scripts/check_task_review.py"):
                self.assertEqual((extracted / name).read_bytes(), (ROOT / name).read_bytes())
            for name in ("README.md", "SKILL.md", "references/usage-faq.md",
                         "commands/spec/new.md", "commands/spec/help.md"):
                document = extracted / name
                for link in re.findall(r"\]\(([^)]+)\)", document.read_text(encoding="utf-8")):
                    if "://" not in link:
                        self.assertTrue((document.parent / link).exists(), f"{name}: missing {link}")

            destination = temporary / "project"
            result = subprocess.run(
                [sys.executable, "-B", str(extracted / "scripts/init_project.py"), "Demo", str(destination),
                 "--deliverable", "Skill", "--entry-point", "Existing assistant", "--confirm-delivery"],
                cwd=temporary, capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue((destination / ".planning/PROJECT.md").is_file())


if __name__ == "__main__":
    unittest.main()

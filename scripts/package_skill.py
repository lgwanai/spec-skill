#!/usr/bin/env python3
"""
Skill Packaging Script

This script packages the spec-driven development skill into a zip file
for distribution and installation.
"""

import fnmatch
import sys
import zipfile
import json
from pathlib import Path
from datetime import datetime

class SkillPackager:
    def __init__(self, skill_path: str = "."):
        self.skill_path = Path(skill_path).resolve()
        self.skill_name = self.skill_path.name
        
        # Output directory and filename
        self.output_dir = self.skill_path / "dist"
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.zip_filename = f"{self.skill_name}_{timestamp}.zip"
        self.zip_path = self.output_dir / self.zip_filename
        
        # Files to include
        self.include_patterns = [
            "SKILL.md",
            "README.md",
            "templates/**/*",
            "references/**/*",
            "scripts/**/*",
            "workflows/**/*",
            "commands/**/*",
            "tests/delivery-forward-test.md",
        ]
        
        # Files to exclude
        self.exclude_patterns = [
            "__pycache__",
            "*.pyc",
            "*.pyo",
            ".DS_Store",
            "Thumbs.db",
        ]
        
        # Required files
        self.required_files = [
            "SKILL.md",
            "README.md",
            "templates/PROJECT.md",
            "templates/ROADMAP.md",
            "templates/PLAN.md",
            "templates/SUMMARY.md",
            "templates/DEBUG.md",
            "templates/task-review.json",
            "templates/integration-review.json",
            "templates/REQUIREMENTS.md",
            "templates/STATE.md",
            "templates/config.json",
            "templates/README.md",
            "references/delivery-selection.md",
            "references/skill-delivery.md",
            "references/usage-faq.md",
            "tests/delivery-forward-test.md",
            "workflows/execute-plan.md",
            "workflows/verify-work.md",
            "workflows/transition.md",
            "workflows/health.md",
            "workflows/worktree.md",
            "commands/spec/new.md",
            "commands/spec/help.md",
            "commands/spec/worktree.md",
            "scripts/init_project.py",
            "scripts/validate_project.py",
            "scripts/validate_plan.py",
            "scripts/check_task_review.py",
            "scripts/task_progress.py",
            "scripts/check_integration_review.py",
            "scripts/validate_trace.py",
            "scripts/worktree_manager.py",
        ]

    def should_exclude(self, file_path: Path) -> bool:
        """Return True when a file should not be packaged."""
        rel_path = file_path.relative_to(self.skill_path).as_posix()
        return any(
            fnmatch.fnmatch(file_path.name, pattern)
            or fnmatch.fnmatch(rel_path, pattern)
            or pattern in rel_path
            for pattern in self.exclude_patterns
        )
    
    def validate_skill_structure(self) -> bool:
        """Validate that the skill has all required files."""
        print("🔍 Validating skill structure...")
        
        missing_files = []
        for file_path in self.required_files:
            full_path = self.skill_path / file_path
            if not full_path.exists():
                missing_files.append(file_path)
                print(f"  ❌ Missing: {file_path}")
            else:
                print(f"  ✅ Found: {file_path}")
        
        if missing_files:
            print(f"\n❌ Missing required files: {', '.join(missing_files)}")
            return False
        
        # Check SKILL.md for required sections
        skill_md_path = self.skill_path / "SKILL.md"
        if skill_md_path.exists():
            content = skill_md_path.read_text(encoding='utf-8')
            required_sections = [
                "## Core Workflow",
                "## Templates",
                "## Implementation Examples",
            ]
            
            missing_sections = []
            for section in required_sections:
                if section not in content:
                    missing_sections.append(section)
            
            if missing_sections:
                print(f"⚠️  SKILL.md missing sections: {', '.join(missing_sections)}")
        
        return True
    
    def create_output_directory(self) -> bool:
        """Create the output directory if it doesn't exist."""
        try:
            self.output_dir.mkdir(parents=True, exist_ok=True)
            print(f"✅ Created output directory: {self.output_dir}")
            return True
        except Exception as e:
            print(f"❌ Failed to create output directory: {e}")
            return False
    
    def collect_files(self) -> list:
        """Collect all files to be included in the package."""
        print("\n📦 Collecting files...")

        collected = {}
        for pattern in self.include_patterns:
            for file_path in self.skill_path.glob(pattern):
                if not file_path.is_file() or self.should_exclude(file_path):
                    continue
                rel_path = file_path.relative_to(self.skill_path).as_posix()
                collected[rel_path] = file_path

        all_files = [collected[rel_path] for rel_path in sorted(collected)]
        for file_path in all_files:
            rel_path = file_path.relative_to(self.skill_path)
            print(f"  ✅ Added: {rel_path}")

        included = set(collected)
        missing_required = [path for path in self.required_files if path not in included]
        if missing_required:
            print(f"\n❌ Package collection missed required files: {', '.join(missing_required)}")
            return []

        print(f"\n📊 Total files collected: {len(all_files)}")
        return all_files
    
    def create_zip_package(self, files: list) -> bool:
        """Create a zip file with all collected files."""
        print(f"\n📁 Creating zip package: {self.zip_path.name}")
        
        try:
            with zipfile.ZipFile(self.zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                for file_path in files:
                    # Calculate relative path within the zip
                    arcname = file_path.relative_to(self.skill_path)
                    
                    # Add file to zip
                    zipf.write(file_path, arcname)
                    print(f"  📄 Added to zip: {arcname}")

            with zipfile.ZipFile(self.zip_path, 'r') as zipf:
                packaged = set(zipf.namelist())
            missing_required = [path for path in self.required_files if path not in packaged]
            if missing_required:
                print(f"❌ Zip package missing required files: {', '.join(missing_required)}")
                return False
            
            # Get file size
            file_size = self.zip_path.stat().st_size
            size_mb = file_size / (1024 * 1024)
            
            print(f"\n✅ Package created successfully!")
            print(f"   📁 Package: {self.zip_path}")
            print(f"   📊 Size: {file_size:,} bytes ({size_mb:.2f} MB)")
            print(f"   📦 Files: {len(files)}")
            
            return True
        except Exception as e:
            print(f"❌ Failed to create zip package: {e}")
            return False
    
    def create_manifest(self, files: list) -> bool:
        """Create a manifest file describing the package."""
        try:
            manifest_path = self.output_dir / f"{self.skill_name}_manifest.json"
            
            manifest = {
                "skill_name": self.skill_name,
                "version": "1.0.0",
                "package_date": datetime.now().isoformat(),
                "package_file": self.zip_filename,
                "files_included": len(files),
                "description": "Spec-Skill - A systematic approach to building software through specification-first development",
                "author": "Spec-Skill Team",
                "requirements": {
                    "python": ">=3.8",
                    "platform": "any"
                },
                "usage": {
                    "initialize_project": "python scripts/init_project.py <project_name> --deliverable <form> --entry-point <caller-and-entry> --confirm-delivery",
                    "validate_project": "python scripts/validate_project.py [project_path]",
                    "documentation": "See SKILL.md for detailed usage instructions"
                }
            }
            
            with open(manifest_path, 'w', encoding='utf-8') as f:
                json.dump(manifest, f, indent=2)
            
            print(f"✅ Created manifest: {manifest_path.name}")
            return True
        except Exception as e:
            print(f"⚠️  Failed to create manifest: {e}")
            return False
    
    def package(self) -> bool:
        """Main packaging method."""
        print(f"🚀 Packaging skill: {self.skill_name}")
        print(f"📁 Skill path: {self.skill_path}")
        
        # Step 1: Validate structure
        if not self.validate_skill_structure():
            print("❌ Skill structure validation failed")
            return False
        
        # Step 2: Create output directory
        if not self.create_output_directory():
            return False
        
        # Step 3: Collect files
        files = self.collect_files()
        if not files:
            print("❌ No files to package")
            return False
        
        # Step 4: Create zip package
        if not self.create_zip_package(files):
            return False
        
        # Step 5: Create manifest
        self.create_manifest(files)
        
        # Step 6: Summary
        print(f"\n{'='*50}")
        print(f"✅ PACKAGING COMPLETE!")
        print(f"{'='*50}")
        print(f"📦 Skill: {self.skill_name}")
        print(f"📁 Package: {self.zip_path}")
        print(f"📊 Size: {self.zip_path.stat().st_size:,} bytes")
        print(f"📄 Files: {len(files)}")
        print(f"{'='*50}")
        print(f"\n📋 Installation Instructions:")
        print(f"1. Extract the zip file to your skills directory")
        print(f"2. The skill will be available as '{self.skill_name}'")
        print(f"3. Use 'spec-skill' to start a new project")
        
        return True

def main():
    """Command-line entry point."""
    import argparse
    parser = argparse.ArgumentParser(description="Package spec-skill into a portable ZIP.")
    parser.add_argument("skill_dir", nargs="?", default=".", help="Path to the skill directory (default: current directory)")
    
    args = parser.parse_args()
    
    # Run the packager
    packager = SkillPackager(args.skill_dir)
    success = packager.package()
    
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()

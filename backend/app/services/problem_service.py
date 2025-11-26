"""Problem file management service"""
import os
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Any

from app.config import settings
from app.models import Problem, ProblemStatus
from app.database import SessionLocal


logger = logging.getLogger(__name__)


class ProblemService:
    """Service for managing problem files"""
    
    def __init__(self):
        self.base_path = Path(settings.problems_base_path)
        self.base_path.mkdir(parents=True, exist_ok=True)
    
    def create_problem_folder(self, problem_name: str) -> tuple[str, str]:
        """
        Create a problem folder with the naming convention:
        YYYY-MM-DD-username-problem-name
        
        If folder already exists, adds a numeric suffix (-2, -3, etc.)
        
        Returns tuple of (folder_path, actual_problem_name)
        """
        date_str = datetime.now().strftime("%Y-%m-%d")
        actual_problem_name = problem_name
        base_folder_name = f"{date_str}-{settings.username}-{problem_name}"
        folder_path = self.base_path / base_folder_name
        
        # If folder exists, add numeric suffix to ensure uniqueness
        if folder_path.exists():
            suffix = 2
            while True:
                actual_problem_name = f"{problem_name}-{suffix}"
                folder_name = f"{date_str}-{settings.username}-{actual_problem_name}"
                folder_path = self.base_path / folder_name
                if not folder_path.exists():
                    break
                suffix += 1
        
        folder_path.mkdir(parents=True, exist_ok=True)
        
        # Create src subdirectory
        src_path = folder_path / "src"
        src_path.mkdir(exist_ok=True)
        
        # DO NOT create __init__.py files per LiveCodeBench guidelines
        # This ensures proper imports and prevents server reload loops
        
        return str(folder_path), actual_problem_name
    
    def write_problem_file(self, folder_path: str, filename: str, content: str):
        """Write a file to the problem folder"""
        file_path = Path(folder_path) / filename
        file_path.parent.mkdir(parents=True, exist_ok=True)
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
    
    def write_metadata(self, folder_path: str, metadata: Dict[str, Any]):
        """Write metadata.json to the problem folder"""
        # Ensure all required fields are present
        required_fields = {
            "name": metadata.get("name", ""),
            "subdomain": metadata.get("subdomain", "code-generation"),
            "entry_point": metadata.get("entry_point", "solve"),
            "dependencies": metadata.get("dependencies", {})
        }
        
        # Add difficulty if present (not always required but good to have)
        if "difficulty" in metadata:
            required_fields["difficulty"] = metadata["difficulty"]
        
        metadata_path = Path(folder_path) / "metadata.json"
        with open(metadata_path, 'w', encoding='utf-8') as f:
            json.dump(required_fields, f, indent=2, ensure_ascii=False)
            f.write('\n')  # Add trailing newline for better git diffs
    
    def read_problem_file(self, folder_path: str, filename: str) -> str:
        """Read a file from the problem folder"""
        file_path = Path(folder_path) / filename
        if not file_path.exists():
            raise FileNotFoundError(f"File {filename} not found in {folder_path}")
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()
    
    def read_metadata(self, folder_path: str) -> Dict[str, Any]:
        """Read metadata.json from the problem folder"""
        metadata_path = Path(folder_path) / "metadata.json"
        if not metadata_path.exists():
            return {}
        with open(metadata_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def get_problem_files(self, folder_path: str) -> list[str]:
        """Get list of files in the problem folder"""
        folder = Path(folder_path)
        if not folder.exists():
            return []
        
        files = []
        for file_path in folder.rglob('*'):
            if file_path.is_file():
                relative_path = file_path.relative_to(folder)
                files.append(str(relative_path))
        return files
    
    def cleanup_problem_folder(self, folder_path: str):
        """Delete a problem folder and all its contents"""
        import shutil
        folder = Path(folder_path)
        if folder.exists():
            shutil.rmtree(folder)
    
    def create_code_generation_problem(
        self,
        problem_name: str,
        problem_txt: str,
        main_py: str,
        test_py: str,
        metadata: Dict[str, Any]
    ) -> tuple[str, str]:
        """
        Create a code-generation problem with all required files
        Returns tuple of (folder_path, actual_problem_name)
        """
        folder_path, actual_name = self.create_problem_folder(problem_name)
        
        # Update metadata with actual name (in case suffix was added)
        metadata["name"] = actual_name
        
        self.write_problem_file(folder_path, "problem.txt", problem_txt)
        self.write_problem_file(folder_path, "src/main.py", main_py)
        self.write_problem_file(folder_path, "test.py", test_py)
        self.write_metadata(folder_path, metadata)
        
        return folder_path, actual_name
    
    def create_self_repair_problem(
        self,
        problem_name: str,
        problem_txt: str,
        buggy_py: str,
        error_txt: str,
        main_py: str,
        test_py: str,
        metadata: Dict[str, Any]
    ) -> tuple[str, str]:
        """
        Create a self-repair problem with all required files
        Returns tuple of (folder_path, actual_problem_name)
        """
        folder_path, actual_name = self.create_problem_folder(problem_name)
        
        # Update metadata with actual name (in case suffix was added)
        metadata["name"] = actual_name
        
        self.write_problem_file(folder_path, "problem.txt", problem_txt)
        self.write_problem_file(folder_path, "buggy.py", buggy_py)
        self.write_problem_file(folder_path, "error.txt", error_txt)
        self.write_problem_file(folder_path, "src/main.py", main_py)
        self.write_problem_file(folder_path, "test.py", test_py)
        self.write_metadata(folder_path, metadata)
        
        return folder_path, actual_name
    
    def save_competitive_problem(
        self,
        winner: Dict[str, Any],
        ranking_details: Dict[str, Any],
        validation_result: Dict[str, Any],
        status: ProblemStatus,
    ) -> int:
        """
        Save a competitively generated problem to database and filesystem.

        Args:
            winner: Winner problem dictionary
            ranking_details: Ranking information
            validation_result: Multi-model validation results
            status: Problem status (ACCEPTED/REJECTED)

        Returns:
            Problem ID
        """
        try:
            # Extract problem data
            problem_type = winner.get("problem_type", "code-generation")
            problem_name = self._generate_problem_name(winner)

            # Create problem folder
            if status == ProblemStatus.ACCEPTED:
                folder_path, problem_name = self._save_problem_files(winner, problem_name)
            else:
                folder_path = None  # Don't save rejected problems to filesystem

            # Save to database
            db = SessionLocal()
            try:
                problem = Problem(
                    name=problem_name,
                    problem_type=problem_type,
                    status=status,
                    folder_path=folder_path,
                    generator_name=winner.get("generator", "unknown"),
                    ranking_score=ranking_details["winner"]["combined_score"],
                    ranking_details=ranking_details,
                    validation_results=validation_result,
                    models_failed=validation_result["failed_models"],
                    models_total=validation_result["total_models"],
                )

                db.add(problem)
                db.commit()
                db.refresh(problem)

                logger.info(
                    f"Saved competitive problem: ID={problem.id}, "
                    f"name={problem_name}, status={status.value}"
                )

                return problem.id

            finally:
                db.close()

        except Exception as e:
            logger.error(f"Failed to save competitive problem: {e}")
            raise

    def _generate_problem_name(self, problem: Dict[str, Any]) -> str:
        """
        Generate a problem name from the problem statement.

        Args:
            problem: Problem dictionary

        Returns:
            Sanitized problem name
        """
        # Try to extract a meaningful name from the problem statement
        statement = problem.get("problem_statement", "")
        
        # Take first line or first 50 chars
        first_line = statement.split("\n")[0] if statement else ""
        name_base = first_line[:50] if first_line else "problem"
        
        # Sanitize: lowercase, replace spaces/special chars with hyphens
        import re
        name = re.sub(r'[^a-z0-9]+', '-', name_base.lower())
        name = name.strip('-')
        
        # Add generator prefix
        generator = problem.get("generator", "unknown").split("-")[0]
        
        return f"{generator}-{name}"

    def _save_problem_files(
        self, problem: Dict[str, Any], problem_name: str
    ) -> tuple[str, str]:
        """
        Save problem files to filesystem.

        Args:
            problem: Problem dictionary
            problem_name: Problem name

        Returns:
            Tuple of (folder_path, actual_problem_name)
        """
        problem_type = problem.get("problem_type", "code-generation")

        if problem_type == "code-generation":
            metadata = {
                "name": problem_name,
                "entry_point": problem.get("entry_point", "solve"),
                "subdomain": "code-generation",
                "dependencies": {},
            }

            folder_path, actual_name = self.create_code_generation_problem(
                problem_name=problem_name,
                problem_txt=problem.get("problem_statement", ""),
                main_py=problem.get("solution", ""),
                test_py=problem.get("tests", ""),
                metadata=metadata,
            )

        else:  # self-repair
            metadata = {
                "name": problem_name,
                "entry_point": problem.get("entry_point", "solve"),
                "subdomain": "self-repair",
                "dependencies": {},
            }

            folder_path, actual_name = self.create_self_repair_problem(
                problem_name=problem_name,
                problem_txt=problem.get("problem_statement", ""),
                buggy_py=problem.get("buggy_code", ""),
                error_txt=problem.get("error_message", ""),
                main_py=problem.get("solution", ""),
                test_py=problem.get("tests", ""),
                metadata=metadata,
            )

        return folder_path, actual_name


# Singleton instance
problem_service = ProblemService()


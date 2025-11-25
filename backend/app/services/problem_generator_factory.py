"""Factory for problem generator services"""
from typing import Protocol, Tuple, Dict, Any

from app.config import settings


class ProblemGeneratorProtocol(Protocol):
    """Protocol defining the interface for problem generators"""
    
    def generate_code_generation_problem(self) -> Tuple[str, str, str, str, Dict[str, Any]]:
        """Generate a code-generation problem
        
        Returns: (problem_name, problem_txt, main_py, test_py, metadata)
        """
        ...
    
    def generate_self_repair_problem(self) -> Tuple[str, str, str, str, str, str, Dict[str, Any]]:
        """Generate a self-repair problem
        
        Returns: (problem_name, problem_txt, buggy_py, error_txt, main_py, test_py, metadata)
        """
        ...


def get_problem_generator() -> ProblemGeneratorProtocol:
    """
    Factory function to get the appropriate problem generator based on configuration
    
    Returns:
        ProblemGeneratorProtocol: The configured problem generator service
    
    Raises:
        ValueError: If the configured generator is invalid or required API keys are missing
    """
    generator_type = settings.problem_generator.lower()
    
    if generator_type == "gemini":
        if not settings.gemini_api_key:
            raise ValueError(
                "GEMINI_API_KEY is required when PROBLEM_GENERATOR=gemini. "
                "Please set it in your .env file."
            )
        
        from app.services.gemini_service import GeminiService
        return GeminiService()
    
    else:
        raise ValueError(
            f"Invalid PROBLEM_GENERATOR: '{generator_type}'. "
            f"Valid options are: 'gemini'"
        )


# Singleton instance - will be initialized based on config
_generator_instance = None


def get_generator_instance() -> ProblemGeneratorProtocol:
    """Get or create the singleton generator instance"""
    global _generator_instance
    
    if _generator_instance is None:
        _generator_instance = get_problem_generator()
    
    return _generator_instance


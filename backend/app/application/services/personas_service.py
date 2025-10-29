"""
Service for handling personas' configuration and behaviour
"""
import os
from typing import Dict


class PersonasService:
    """Service for managing different personas in the chatbot"""

    def __init__(self):
        self.prompts_path = os.path.join(os.path.dirname(__file__), '..', 'data')
        self.prompts = self._load_prompts()

    def _load_prompts(self) -> Dict[str, str]:
        """Load prompts from text files into a dictionary"""
        prompts = {}

        # Load English prompts with cross-language key mapping
        persona_files = {
            "student": "student_prompt.txt",
            "teacher": "teacher_prompt.txt",
            "parent": "parent_prompt.txt",
            # Romanian compatibility keys
            "elev": "student_prompt.txt",
            "profesor": "teacher_prompt.txt",
            "parinte": "parent_prompt.txt"
        }

        for persona, filename in persona_files.items():
            try:
                with open(os.path.join(self.prompts_path, filename), 'r', encoding='utf-8') as f:
                    prompts[persona] = f.read()
            except FileNotFoundError:
                print(f"Warning: Prompt file not found for {persona}: {filename}")
        return prompts

    def get_system_prompt(self, persona: str) -> str:
        return self.prompts.get(persona, self.prompts.get("parent", ""))

    @staticmethod
    def get_model_parameters(persona: str) -> Dict[str, float]:
        """
        Returns model parameters customized for the selected persona

        Args:
            persona: The persona to use (language agnostic)

        Returns:
            dict: Model parameters for the specified persona
        """
        # Normalize persona names to Romanian keys for parameter lookup
        persona_map = {
            "student": "elev",
            "teacher": "profesor",
            "parent": "parinte",
            "elev": "elev",
            "profesor": "profesor",
            "parinte": "parinte"
        }

        normalized_persona = persona_map.get(persona, "elev")

        parameters = {
            "elev": {  # Stale persona, frontend won't call "elev" anymore
                "temperature": 0.7,
                "max_tokens": 550  # Increased from 400
            },
            "profesor": {
                "temperature": 0.3,
                "max_tokens": 550  # Increased from 450
            },
            "parinte": {
                "temperature": 0.3,
                "max_tokens": 550  # Increased from 450
            }
        }
        return parameters.get(normalized_persona, parameters["elev"])

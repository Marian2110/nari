"""
Service for handling personas' configuration and behaviour
"""
import json
import os
from typing import List, Dict


class PersonasService:
    """Service for managing different personas in the chatbot"""

    def __init__(self):
        self.prompts_path = os.path.join(os.path.dirname(__file__), '..', 'data')
        self.prompts = self._load_prompts()
        self.examples = self._load_examples()

    def _load_prompts(self) -> Dict[str, str]:
        """Load prompts from text files into a dictionary"""
        prompts = {}
        persona_files = {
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

    def _load_examples(self) -> Dict[str, List[Dict[str, str]]]:
        """Load persona examples from JSON file"""
        examples_path = os.path.join(self.prompts_path, 'personas_examples.json')
        try:
            with open(examples_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError) as e:
            print(f"Warning: Could not load examples from {examples_path}: {e}")
            return {}

    def get_system_prompt(self, persona: str) -> str:
        """
        Returns a personalised system prompt based on the selected persona, including examples.

        Args:
            persona: The persona to use ("elev", "profesor", or "parinte")

        Returns:
            str: The detailed system prompt for the specified persona
        """
        # Handle unknown personas by defaulting to "elev"
        if persona not in self.prompts:
            persona = "elev"
        
        base_prompt = self.prompts.get(persona, self.prompts.get("elev", ""))

        # Map Romanian persona to sheet names from Excel
        persona_key_map = {
            "parinte": "parinti",
            "elev": "elevi",
            "profesor": "profesori"
        }
        
        examples = self.examples.get(persona_key_map.get(persona, ''), [])
        
        if not examples:
            return base_prompt

        # Add examples to the prompt
        examples_text = "\n\n--- EXEMPLE DE CONVERSAȚII ---"
        for ex in examples:
            examples_text += f"\n\nÎntrebare: {ex['question']}\nRăspuns Așteptat: {ex['answer']}"
        
        return f"{base_prompt}{examples_text}"

    @staticmethod
    def get_model_parameters(persona: str) -> Dict[str, float]:
        """
        Returns model parameters customized for the selected persona

        Args:
            persona: The persona to use ("elev", "profesor", or "parinte")

        Returns:
            dict: Model parameters for the specified persona
        """
        parameters = {
            "elev": {
                "temperature": 0.7,  # More creative for students
                "max_tokens": 800
            },
            "profesor": {
                "temperature": 0.4,  # More precise and factual for teachers
                "max_tokens": 1200
            },
            "parinte": {
                "temperature": 0.6,  # Balance between creativity and precision
                "max_tokens": 1000
            }
        }
        return parameters.get(persona, parameters["elev"])

    @staticmethod
    def get_persona_description(persona: str) -> str:
        """
        Returns a description of the selected persona

        Args:
            persona: The persona to describe

        Returns:
            str: Description of the specified persona
        """
        descriptions = {
            "elev": "Asistent pentru elevi - oferă explicații simple și încurajatoare",
            "profesor": "Asistent pentru profesori - oferă informații metodologice și academice",
            "parinte": "Asistent pentru părinți - oferă sfaturi practice pentru sprijinirea copiilor"
        }
        return descriptions.get(persona, descriptions["elev"])

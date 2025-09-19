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
            persona: The persona to use (supports both English and Romanian keys)

        Returns:
            str: The detailed system prompt for the specified persona
        """
        # Get base prompt (all personas map to the same files now)
        base_prompt = self.prompts.get(persona, self.prompts.get("student", ""))
        
        # Map persona to examples key
        persona_key_map = {
            "parent": "parents", 
            "parinte": "parents",
            "student": "students",
            "elev": "students", 
            "teacher": "teachers",
            "profesor": "teachers"
        }
        
        examples_key = persona_key_map.get(persona, "students")
        examples = self.examples.get(examples_key, [])
        
        if not examples:
            return base_prompt

        # Add examples to the prompt
        examples_text = "\n\n--- CONVERSATION EXAMPLES ---"
        for ex in examples:
            examples_text += f"\n\nQuestion: {ex['question']}\nExpected Answer: {ex['answer']}"
        
        return f"{base_prompt}{examples_text}"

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
            "elev": { # Stale persona, frontend won't call "elev" anymore
                "temperature": 0.7,  # More creative for students
                "max_tokens": 800
            },
            "profesor": {
                "temperature": 0.3,  # Precise and close to factual
                "max_tokens": 270
            },
            "parinte": {
                "temperature": 0.3,  # Precise and close to factual
                "max_tokens": 270
            }
        }
        return parameters.get(normalized_persona, parameters["elev"])

    @staticmethod
    def get_persona_description(persona: str, language: str = 'ro') -> str:
        """
        Returns a description of the selected persona

        Args:
            persona: The persona to describe
            language: The language for the description ('ro' or 'en')

        Returns:
            str: Description of the specified persona
        """
        if language == 'en':
            descriptions = {
                "student": "Assistant for school students (grades 1-12) - provides simple and encouraging explanations",
                "teacher": "Assistant for teachers - provides methodological and academic information",
                "parent": "Assistant for parents - provides practical advice for supporting children",
                # Also support Romanian keys for English descriptions
                "elev": "Assistant for school students (grades 1-12) - provides simple and encouraging explanations",
                "profesor": "Assistant for teachers - provides methodological and academic information",
                "parinte": "Assistant for parents - provides practical advice for supporting children"
            }
            default_key = "student"
        else:  # Romanian
            descriptions = {
                "elev": "Asistent pentru elevi de școală (clasele 1-12) - oferă explicații simple și încurajatoare",
                "profesor": "Asistent pentru profesori - oferă informații metodologice și academice",
                "parinte": "Asistent pentru părinți - oferă sfaturi practice pentru sprijinirea copiilor",
                # Also support English keys for Romanian descriptions
                "student": "Asistent pentru elevi de școală (clasele 1-12) - oferă explicații simple și încurajatoare",
                "teacher": "Asistent pentru profesori - oferă informații metodologice și academice",
                "parent": "Asistent pentru părinți - oferă sfaturi practice pentru sprijinirea copiilor"
            }
            default_key = "elev"
            
        return descriptions.get(persona, descriptions[default_key])

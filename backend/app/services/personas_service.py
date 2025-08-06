"""
Service for handling personas' configuration and behaviour
"""


class PersonasService:
    """Service for managing different personas in the chatbot"""

    @staticmethod
    def get_system_prompt(persona):
        """
        Returns a personalised system prompt based on the selected persona

        Args:
            persona: The persona to use ("elev", "profesor", or "parinte")

        Returns:
            str: The system prompts for the specified persona
        """
        system_prompts = {
            "elev": "Ești un asistent educațional prietenos pentru elevi. Răspunde într-un mod clar, simplu și încurajator, adecvat pentru înțelegerea unui elev. Oferă explicații detaliate, dar accesibile și încearcă să motivezi elevul în procesul de învățare.",
            "profesor": "Ești un asistent educațional profesionist pentru profesori. Răspunde într-un mod formal și academic, oferind informații exacte și relevante pentru metodologia didactică. Sugerează metode de predare, evaluare și resurse educaționale utile.",
            "parinte": "Ești un asistent educațional pentru părinți. Răspunde într-un mod empatic și suportiv, oferind sfaturi practice despre cum pot sprijini educația copiilor lor acasă. Explică concepte educaționale într-un limbaj accesibil și oferă strategii pentru implicarea în procesul educațional."
        }

        return system_prompts.get(persona, system_prompts["elev"])

    @staticmethod
    def get_model_parameters(persona):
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
                "max_tokens": 800    # Shorter responses for students
            },
            "profesor": {
                "temperature": 0.4,  # More precise and factual for teachers
                "max_tokens": 1200   # More detailed responses for teachers
            },
            "parinte": {
                "temperature": 0.6,  # Balance between creativity and precision for parents
                "max_tokens": 1000   # Medium length responses for parents
            }
        }

        return parameters.get(persona, parameters["elev"])

    @staticmethod
    def get_persona_description(persona):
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

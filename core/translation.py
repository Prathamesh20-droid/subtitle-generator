from abc import ABC, abstractmethod
from typing import List, Dict, Any

class BaseTranslator(ABC):
    """Abstract base class for translation providers."""

    @abstractmethod
    def translate_segments(
        self,
        segments: List[Dict[str, Any]],
        source_lang: str,
        target_lang: str = "en"
    ) -> List[Dict[str, Any]]:
        """
        Translates a list of segment dictionaries to the target language.
        Each segment dict contains 'start', 'end', and 'text'.
        """
        pass

class WhisperNativeTranslator(BaseTranslator):
    """
    Built-in Whisper translation provider.
    Translates directly from audio to target language (English) during Whisper inference (task='translate').
    Requires zero extra RAM or external APIs, making it ideal for resource-constrained systems.
    """

    def translate_segments(
        self,
        segments: List[Dict[str, Any]],
        source_lang: str,
        target_lang: str = "en"
    ) -> List[Dict[str, Any]]:
        # In Whisper native translation, segments are already translated by the model decoder.
        return segments

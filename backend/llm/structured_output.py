"""
Structured output parser for NVIDIA LLM responses using Pydantic schemas.
"""
import json
import re
from typing import Type, TypeVar, Optional
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)

class StructuredOutputParser:
    @staticmethod
    def parse_json(raw_text: str, target_model: Type[T]) -> Optional[T]:
        """
        Extracts JSON block from LLM output (even if surrounded by markdown ticks or reasoning)
        and parses into Pydantic model.
        """
        try:
            # Look for markdown code fence ```json ... ```
            match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", raw_text)
            if match:
                payload = match.group(1).strip()
            else:
                # Look for first { to last }
                brace_match = re.search(r"(\{[\s\S]*\})", raw_text)
                payload = brace_match.group(1).strip() if brace_match else raw_text.strip()

            data = json.loads(payload)
            return target_model(**data)
        except Exception:
            return None

structured_parser = StructuredOutputParser()

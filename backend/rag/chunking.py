"""
Chunking utilities for text, stack traces, code snippets, and API specifications.
"""
from typing import List

class TextChunker:
    @staticmethod
    def chunk_text(text: str, chunk_size: int = 1000, chunk_overlap: int = 150) -> List[str]:
        """
        Splits text into sliding windows with overlap.
        Preserves line breaks and structure where possible.
        """
        if not text:
            return []

        if len(text) <= chunk_size:
            return [text.strip()]

        chunks = []
        start = 0
        text_len = len(text)

        while start < text_len:
            end = start + chunk_size
            if end >= text_len:
                chunks.append(text[start:].strip())
                break

            # Find nearest newline or space to break cleanly
            break_pt = text.rfind("\n", start + chunk_overlap, end)
            if break_pt == -1:
                break_pt = text.rfind(" ", start + chunk_overlap, end)
            if break_pt == -1 or break_pt <= start:
                break_pt = end

            chunks.append(text[start:break_pt].strip())
            start = break_pt - chunk_overlap if break_pt - chunk_overlap > start else break_pt

        return [c for c in chunks if c]

text_chunker = TextChunker()

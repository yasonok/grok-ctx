"""grok-ctx: a tiny local context service.

It merges short "memory" notes and document chunks into one budgeted text
block, then hands that block to an OpenAI-compatible chat endpoint (xAI by
default) so the answer can be grounded in the local corpus.

Everything ships with a fictional demo corpus so the project runs offline.
"""

__version__ = "1.0.0"

__all__ = ["__version__"]

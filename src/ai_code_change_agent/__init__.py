"""AI Code Change Agent."""

import os

__version__ = "0.1.0"

# LangChain exports every run to LangSmith by itself when the process environment asks for it, and
# prompts carry Jira and repository content. Switched off before anything imports LangChain:
# LANGSMITH_TRACING_V2 outranks the other names the SDK reads, and the removed v1 names would make
# LangChain raise on every call once tracing is off.
os.environ["LANGSMITH_TRACING_V2"] = "false"
os.environ.pop("LANGCHAIN_TRACING", None)
os.environ.pop("LANGCHAIN_HANDLER", None)

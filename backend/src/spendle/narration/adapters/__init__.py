"""The narration area's adapters: the model provider client, the settings, and the records.

Slice 10.1 adds the OpenAI-style client, built on `httpx` (`LLM-R11`), which is the only thing in
this area that opens a socket. Slice 10.2 adds the rest: the settings and the call records as
SQLAlchemy tables and repositories, the resolver the scheme rule of `LLM-R07` needs, and the
database that
hands them over one transaction at a time.
"""

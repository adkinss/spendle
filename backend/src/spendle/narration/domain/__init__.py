"""The narration rules: what one exchange with the provider is, and what can go wrong in it.

Nothing here opens a socket or reads a setting. The payload is built from the summary figures of
`LLM-R12` and the instruction sent beside it is `LLM-R16`'s, so both are decided here before a call
is made; and the three refusals of `LLM-R09` are the sentences a screen shows when the provider
cannot be read. What the reply *means* — whether it names an amount of its own (`LLM-R19`) — is a
judgement about an answer that arrived, and it belongs to the use case that asks for one.
"""

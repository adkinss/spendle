"""The connection rules: the address rule, and the Account Set as the source reported it.

Nothing here opens a socket or reads a setting. Which addresses may be called is a rule about an
address (`SYN-R03`), so it is decided here and the resolution that feeds it is the adapter's; and
what a source reported is a record of the source's own values (`SYN-R14`), so the conversions of
slice 3.6 — a decimal string to minor units, a posted instant to a calendar date — are not here.
"""

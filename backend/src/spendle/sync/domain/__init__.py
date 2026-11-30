"""The connection rules: the setup token, the address it names, and who may manage a connection.

Nothing here opens a socket or reads a setting. Which addresses may be called is a rule about an
address (`SYN-R03`), so it is decided here and the resolution that feeds it is the adapter's. What a
source reported is a record of the source's own values (`SYN-R14`), so the conversions of slice 3.6
— a decimal string to minor units, a posted instant to a calendar date — are not here. And a pasted
setup token is read here (`SYN-R02`) before any request is made, so a token that names nothing is a
refusal rather than a failed call.

`addresses.py` also holds the other half of `SYN-R11`: how a URL is written down when one has to be
written down at all.
"""

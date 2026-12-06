"""The narration area: everything `specs/010-ai-insights.md` owns.

The rules live in `domain/`, the use cases in `application/`, the provider client in `adapters/` and
the routes in `api/` (`PLAN.md` section 3). This is the one area of Spendle that talks to a system
the household does not own, so what may leave the machine (`LLM-R12`, `LLM-R13`) and what each call
leaves behind (`LLM-R24`) are this area's own rules rather than the client's.
"""

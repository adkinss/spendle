"""The tags area: everything `specs/013-tags.md` owns.

The rules live in `domain/`, the use cases in `application/`, the database in `adapters/` and the
routes in `api/` (`PLAN.md` section 3). `tests/unit/test_layering.py` fails the build when an arrow
between those layers points the wrong way.

**A tag is not a category.** A category is the one bucket a transaction is counted in, and every
figure the household reads is built from it (`CAT-R29`). A tag is a word a member puts on a
transaction as well, as many as they like, and no figure is built from one (`TAG-R01` to `R21`).
"""

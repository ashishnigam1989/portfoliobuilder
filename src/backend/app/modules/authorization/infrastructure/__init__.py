"""Authorization persistence boundary.

This module owns no tables (DOC-P5-06). It must not gain a private ORM
model. Decision cache, when added, goes through core Redis.
"""

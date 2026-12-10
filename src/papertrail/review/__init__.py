"""The local review workbench's data layer: label CSVs, cached abstracts, read-only graph queries.

Never calls an LLM, never writes to Neo4j, writes only CSV files under ``docs/reviews/``, and
never reads model-suggested labels (the human labels blind; tests enforce all of this).
"""

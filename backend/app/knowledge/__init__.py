"""Knowledge base (retrieval-grounded generation) for SERP AI.

Short paraphrased notes of public search-engine guidance are chunked, embedded and stored in
PostgreSQL (pgvector). Agent 7 retrieves the passages relevant to each diagnosed issue and attaches
them to the explanation as references. Retrieval never changes detection or scoring.
"""

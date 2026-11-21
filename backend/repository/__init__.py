"""JSON file storage behind a repository interface (spec 01 FND-14, FND-15; spec 08 USR-04).

All data is JSON files under one data folder. Writes are atomic. The repository checks the shape
of a record, never whether it is valid: quotes, sources and links belong to the verifiers.
"""

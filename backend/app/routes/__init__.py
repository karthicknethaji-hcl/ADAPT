"""The API routes. They are thin: parse the request, call a service, turn a typed error into a body
that names what failed, what was kept and whether to retry (backend rules)."""

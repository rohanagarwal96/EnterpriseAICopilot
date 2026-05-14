# ADR-003: PostgreSQL as primary database

## Status
Accepted

## Context
Paperless-ngx needs full-text search across document content, titles, and metadata.
SQLite was used in earlier versions but lacks the full-text search capabilities needed
for large document collections. The project evaluated PostgreSQL and SQLite for the
production deployment recommendation.

## Decision
Use PostgreSQL as the recommended (and default Docker Compose) database. PostgreSQL
provides native full-text search via tsvector and tsquery, which paperless-ngx
uses for the search backend when PAPERLESS_DBENGINE=postgresql.

## Consequences
- Full-text search is performed in-database without a separate search engine
- Docker Compose deployments include a PostgreSQL container by default
- SQLite remains supported for small/single-user deployments
- Database migrations must be tested against both engines in CI

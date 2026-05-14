# ADR-001: Django over FastAPI for document processing

## Status
Accepted

## Context
Paperless-ngx is a document management system that requires a mature ORM for complex
database queries across documents, tags, correspondents, and document types. The
initial prototype used Flask but the team evaluated Django and FastAPI as the primary
framework for v1.0. Django's admin interface, ORM, and migration system were considered
essential for a project that manages persistent document metadata.

## Decision
Use Django as the primary web framework for the backend. FastAPI is used for the
REST API layer via django-ninja, giving us async-capable endpoints while retaining
Django's ORM, admin, and authentication.

## Consequences
- Django ORM handles complex filtering across document metadata fields
- Django Admin provides a management interface without custom code
- Celery integrates naturally via django-celery-results
- The team must maintain familiarity with both Django patterns and async Python

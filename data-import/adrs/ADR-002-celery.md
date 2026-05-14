# ADR-002: Celery for async task queue

## Status
Accepted

## Context
Document consumption in paperless-ngx involves CPU-intensive operations: OCR via
Tesseract, barcode detection, thumbnail generation, and classifier training. These
cannot run synchronously in web request handlers without blocking the server. A
task queue was required to offload these operations to background workers.

## Decision
Use Celery with Redis as the message broker for all background document processing
tasks. The consumer pipeline (DocumentConsumer) submits tasks to Celery workers
which run the full processing chain: pre-consume hooks, classifier, OCR, post-consume
hooks, and indexing.

## Consequences
- Document consumption is fully async; users get immediate feedback via task status
- Redis is a required infrastructure dependency
- Worker scaling is independent of web server scaling
- Failed tasks can be retried with exponential backoff via Celery's retry mechanism

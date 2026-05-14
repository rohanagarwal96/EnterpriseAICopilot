# ADR-004: Tesseract for OCR engine

## Status
Accepted

## Context
The core value proposition of paperless-ngx is making scanned documents searchable.
This requires an OCR engine to extract text from images and PDFs. The project
evaluated Tesseract, EasyOCR, and cloud OCR services (AWS Textract, Google Vision).

## Decision
Use Tesseract (via pytesseract and direct subprocess calls) as the default OCR
engine. Tesseract is open-source, runs entirely on-premises with no data leaving
the user's network, supports 100+ languages via language packs, and integrates with
ocrmypdf for PDF-specific OCR workflows.

## Consequences
- No OCR costs or data privacy concerns from cloud services
- OCR quality is lower than cloud services for degraded documents
- Language support requires installing Tesseract language packs
- ocrmypdf wraps Tesseract to produce searchable PDFs with embedded text layers

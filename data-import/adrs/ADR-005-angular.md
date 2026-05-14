# ADR-005: Angular for frontend framework

## Status
Accepted

## Context
Paperless-ngx requires a rich single-page application for document browsing, tagging,
bulk operations, and the document editor. The team evaluated React, Vue, and Angular
for the src-ui/ frontend rewrite from the original Django templates.

## Decision
Use Angular (TypeScript) as the frontend framework. The src-ui/ directory contains
a full Angular application with Angular Material components, NgRx for state management,
and a comprehensive test suite using Karma and Jasmine.

## Consequences
- TypeScript provides type safety across the entire frontend codebase
- Angular Material provides consistent UI components without custom CSS
- NgRx adds complexity but enables predictable state management for bulk operations
- The Angular CLI handles builds, tests, and code generation
- Bundle size is larger than React/Vue equivalents but acceptable for a self-hosted tool

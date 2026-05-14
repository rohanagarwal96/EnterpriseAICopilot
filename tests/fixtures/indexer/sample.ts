// Sample TypeScript file for chunker tests
// This file is intentionally verbose to test token-based chunking

export interface Document {
  id: string;
  title: string;
  content: string;
  tags: string[];
  createdAt: Date;
  updatedAt: Date;
}

export interface User {
  id: string;
  email: string;
  name: string;
  role: "admin" | "user";
}

export function processDocument(doc: Document): string {
  return `${doc.title}: ${doc.content}`;
}

export function formatUser(user: User): string {
  return `${user.name} <${user.email}>`;
}

export function filterByTag(documents: Document[], tag: string): Document[] {
  return documents.filter(doc => doc.tags.includes(tag));
}

export function sortByDate(documents: Document[]): Document[] {
  return [...documents].sort(
    (a, b) => b.createdAt.getTime() - a.createdAt.getTime()
  );
}

export const DEFAULT_PAGE_SIZE = 20;
export const MAX_CONTENT_LENGTH = 10000;
export const SUPPORTED_LANGUAGES = ["python", "typescript", "javascript"];

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

os.environ.setdefault("JWT_SECRET", "test-secret-minimum-32-chars-long!!")
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault("QDRANT_URL", "http://localhost:6333")
os.environ.setdefault("AZURE_OPENAI_ENDPOINT", "https://test.openai.azure.com/")
os.environ.setdefault("AZURE_OPENAI_API_KEY", "test-api-key")
os.environ.setdefault("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "test-embedding")
os.environ.setdefault("AZURE_OPENAI_API_VERSION", "2024-02-01")
os.environ.setdefault("PAPERLESS_REPO_PATH", "/tmp/test-paperless")
os.environ.setdefault("DATABASE_URL", "postgresql://u:p@localhost/test")

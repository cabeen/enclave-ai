"""RAG Service - Document ingestion and retrieval for Enclave AI."""

import os
import sys
import asyncio
from typing import List, Dict, Any, Optional

import asyncpg
import httpx

# Document parsing libraries
try:
    import fitz  # PyMuPDF
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False
    print("WARNING: PyMuPDF not installed, PDF parsing disabled", file=sys.stderr)

try:
    from docx import Document
    HAS_DOCX = True
except ImportError:
    HAS_DOCX = False
    print("WARNING: python-docx not installed, DOCX parsing disabled", file=sys.stderr)

try:
    import tiktoken
    HAS_TIKTOKEN = True
except ImportError:
    HAS_TIKTOKEN = False
    print("WARNING: tiktoken not installed, using approximate token counting", file=sys.stderr)


# Configuration
DATABASE_URL = os.getenv("DATABASE_URL", "")
LITELLM_URL = os.getenv("LITELLM_URL", "http://litellm:4000")
LITELLM_MASTER_KEY = os.getenv("LITELLM_MASTER_KEY", "")

# Embedding model configuration
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "ollama/nomic-embed-text")
EMBEDDING_DIMENSION = 768  # nomic-embed-text dimension

# Chunking configuration
CHUNK_SIZE = 500  # tokens
CHUNK_OVERLAP = 50  # tokens

# Database pool
_pool: Optional[asyncpg.Pool] = None


async def get_pool() -> asyncpg.Pool:
    """Get or create database connection pool."""
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(DATABASE_URL, min_size=2, max_size=10)
    return _pool


def count_tokens(text: str) -> int:
    """Count tokens in text."""
    if HAS_TIKTOKEN:
        try:
            enc = tiktoken.get_encoding("cl100k_base")
            return len(enc.encode(text))
        except Exception:
            pass
    # Approximate: ~4 characters per token
    return len(text) // 4


def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[str]:
    """Split text into overlapping chunks based on token count."""
    if not text.strip():
        return []

    # Split into paragraphs first
    paragraphs = text.split('\n\n')
    chunks = []
    current_chunk = ""
    current_tokens = 0

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        para_tokens = count_tokens(para)

        # If paragraph alone exceeds chunk size, split it
        if para_tokens > chunk_size:
            # Save current chunk if not empty
            if current_chunk:
                chunks.append(current_chunk.strip())
                current_chunk = ""
                current_tokens = 0

            # Split long paragraph by sentences
            sentences = para.replace('. ', '.\n').split('\n')
            for sentence in sentences:
                sentence = sentence.strip()
                if not sentence:
                    continue
                sent_tokens = count_tokens(sentence)
                if current_tokens + sent_tokens <= chunk_size:
                    current_chunk += " " + sentence if current_chunk else sentence
                    current_tokens += sent_tokens
                else:
                    if current_chunk:
                        chunks.append(current_chunk.strip())
                    current_chunk = sentence
                    current_tokens = sent_tokens
        else:
            # Add paragraph to current chunk
            if current_tokens + para_tokens <= chunk_size:
                current_chunk += "\n\n" + para if current_chunk else para
                current_tokens += para_tokens
            else:
                # Save current chunk and start new one with overlap
                if current_chunk:
                    chunks.append(current_chunk.strip())

                # Get overlap from end of previous chunk
                if overlap > 0 and chunks:
                    overlap_text = get_overlap_text(chunks[-1], overlap)
                    current_chunk = overlap_text + "\n\n" + para if overlap_text else para
                    current_tokens = count_tokens(current_chunk)
                else:
                    current_chunk = para
                    current_tokens = para_tokens

    # Don't forget the last chunk
    if current_chunk:
        chunks.append(current_chunk.strip())

    return chunks


def get_overlap_text(text: str, target_tokens: int) -> str:
    """Get approximately the last N tokens worth of text."""
    if HAS_TIKTOKEN:
        try:
            enc = tiktoken.get_encoding("cl100k_base")
            tokens = enc.encode(text)
            if len(tokens) <= target_tokens:
                return text
            overlap_tokens = tokens[-target_tokens:]
            return enc.decode(overlap_tokens)
        except Exception:
            pass

    # Approximate: take last N*4 characters
    chars = target_tokens * 4
    if len(text) <= chars:
        return text
    return text[-chars:]


def parse_pdf(file_path: str) -> str:
    """Extract text from PDF file."""
    if not HAS_PYMUPDF:
        raise RuntimeError("PyMuPDF not installed")

    text_parts = []
    with fitz.open(file_path) as doc:
        for page in doc:
            text_parts.append(page.get_text())

    return "\n\n".join(text_parts)


def parse_docx(file_path: str) -> str:
    """Extract text from DOCX file."""
    if not HAS_DOCX:
        raise RuntimeError("python-docx not installed")

    doc = Document(file_path)
    paragraphs = [para.text for para in doc.paragraphs if para.text.strip()]
    return "\n\n".join(paragraphs)


def parse_text(file_path: str) -> str:
    """Read plain text file."""
    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
        return f.read()


def parse_document(file_path: str, file_type: str) -> str:
    """Parse document and extract text based on file type."""
    if file_type == 'pdf':
        return parse_pdf(file_path)
    elif file_type in ('docx', 'doc'):
        return parse_docx(file_path)
    else:
        return parse_text(file_path)


async def generate_embedding(text: str) -> List[float]:
    """Generate embedding for text using Ollama directly."""
    # Call Ollama directly for embeddings (more reliable than going through LiteLLM)
    ollama_host = os.getenv("OLLAMA_HOST", "http://host.docker.internal:11434")
    model_name = EMBEDDING_MODEL.replace("ollama/", "")  # Remove ollama/ prefix

    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{ollama_host}/api/embeddings",
            json={
                "model": model_name,
                "prompt": text
            },
            timeout=60.0
        )

        if response.status_code != 200:
            raise RuntimeError(f"Embedding API error: {response.status_code} - {response.text}")

        data = response.json()
        return data["embedding"]


async def ingest_document(
    document_id: int,
    file_path: str,
    file_type: str,
    original_name: str
) -> Dict[str, Any]:
    """
    Ingest a document: parse, chunk, embed, and store in database.

    Returns status information about the ingestion.
    """
    try:
        # Parse document
        print(f"Parsing document: {original_name} ({file_type})", file=sys.stderr)
        text = parse_document(file_path, file_type)

        if not text.strip():
            return {"success": False, "error": "Document contains no extractable text"}

        # Chunk text
        print(f"Chunking document into ~{CHUNK_SIZE} token chunks", file=sys.stderr)
        chunks = chunk_text(text, CHUNK_SIZE, CHUNK_OVERLAP)

        if not chunks:
            return {"success": False, "error": "No chunks generated from document"}

        print(f"Generated {len(chunks)} chunks", file=sys.stderr)

        # Generate embeddings and store chunks
        pool = await get_pool()

        for i, chunk_content in enumerate(chunks):
            print(f"Processing chunk {i+1}/{len(chunks)}", file=sys.stderr)

            # Generate embedding
            embedding = await generate_embedding(chunk_content)

            # Convert embedding list to PostgreSQL vector format string
            embedding_str = '[' + ','.join(str(x) for x in embedding) + ']'

            # Store in database
            async with pool.acquire() as conn:
                await conn.execute('''
                    INSERT INTO document_chunks (document_id, chunk_index, content, embedding)
                    VALUES ($1, $2, $3, $4::vector)
                ''', document_id, i, chunk_content, embedding_str)

        return {
            "success": True,
            "chunks_created": len(chunks),
            "document_id": document_id
        }

    except Exception as e:
        print(f"Error ingesting document: {e}", file=sys.stderr)
        return {"success": False, "error": str(e)}


async def query_documents(
    user_email: str,
    query: str,
    top_k: int = 5
) -> List[Dict[str, Any]]:
    """
    Query the user's documents using vector similarity search.

    Returns the most relevant chunks with their source documents.
    """
    try:
        # Generate query embedding
        query_embedding = await generate_embedding(query)

        # Convert embedding list to PostgreSQL vector format string
        embedding_str = '[' + ','.join(str(x) for x in query_embedding) + ']'

        # Search for similar chunks (user's documents only)
        pool = await get_pool()
        async with pool.acquire() as conn:
            rows = await conn.fetch('''
                SELECT
                    dc.id,
                    dc.content,
                    dc.chunk_index,
                    d.original_name as source,
                    d.id as document_id,
                    1 - (dc.embedding <=> $1::vector) as similarity
                FROM document_chunks dc
                JOIN documents d ON dc.document_id = d.id
                WHERE d.user_email = $2 AND d.status = 'ready'
                ORDER BY dc.embedding <=> $1::vector
                LIMIT $3
            ''', embedding_str, user_email, top_k)

            results = []
            for row in rows:
                results.append({
                    "chunk_id": row["id"],
                    "content": row["content"],
                    "chunk_index": row["chunk_index"],
                    "source": row["source"],
                    "document_id": row["document_id"],
                    "similarity": float(row["similarity"])
                })

            return results

    except Exception as e:
        print(f"Error querying documents: {e}", file=sys.stderr)
        return []


async def delete_document_chunks(document_id: int) -> bool:
    """Delete all chunks for a document."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.execute('''
                DELETE FROM document_chunks WHERE document_id = $1
            ''', document_id)
        return True
    except Exception as e:
        print(f"Error deleting chunks: {e}", file=sys.stderr)
        return False


async def get_document_stats(user_email: str) -> Dict[str, Any]:
    """Get statistics about user's documents."""
    try:
        pool = await get_pool()
        async with pool.acquire() as conn:
            stats = await conn.fetchrow('''
                SELECT
                    COUNT(DISTINCT d.id) as document_count,
                    COUNT(dc.id) as chunk_count,
                    SUM(d.file_size) as total_size
                FROM documents d
                LEFT JOIN document_chunks dc ON d.id = dc.document_id
                WHERE d.user_email = $1 AND d.status = 'ready'
            ''', user_email)

            return {
                "document_count": stats["document_count"] or 0,
                "chunk_count": stats["chunk_count"] or 0,
                "total_size": stats["total_size"] or 0
            }
    except Exception as e:
        print(f"Error getting document stats: {e}", file=sys.stderr)
        return {"document_count": 0, "chunk_count": 0, "total_size": 0}

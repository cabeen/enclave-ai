"""Document service - document upload and management for RAG."""

import logging
import os
import uuid
from typing import Optional, List, Dict, Any

import httpx
import aiofiles

from ..database import get_pool
from ..config import ADMIN_SERVICE_URL

logger = logging.getLogger(__name__)

# Upload directory configuration
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "/app/uploads")


def get_user_upload_dir(user_email: str) -> str:
    """Get the upload directory for a user."""
    # Sanitize email for directory name
    safe_email = user_email.replace("@", "_at_").replace(".", "_")
    user_dir = os.path.join(UPLOAD_DIR, safe_email)
    os.makedirs(user_dir, exist_ok=True)
    return user_dir


def get_file_type(filename: str) -> str:
    """Determine file type from filename."""
    lower = filename.lower()
    if lower.endswith(".pdf"):
        return "pdf"
    elif lower.endswith(".docx"):
        return "docx"
    elif lower.endswith(".doc"):
        return "doc"
    elif lower.endswith(".txt"):
        return "text"
    elif lower.endswith(".md"):
        return "markdown"
    else:
        return "text"  # Default to text


async def upload_document(
    user_email: str,
    filename: str,
    content: bytes
) -> Dict[str, Any]:
    """Save an uploaded document and queue it for processing."""

    # Generate unique filename
    file_ext = os.path.splitext(filename)[1]
    unique_filename = f"{uuid.uuid4()}{file_ext}"

    # Save file to user's directory
    user_dir = get_user_upload_dir(user_email)
    file_path = os.path.join(user_dir, unique_filename)

    async with aiofiles.open(file_path, 'wb') as f:
        await f.write(content)

    file_type = get_file_type(filename)
    file_size = len(content)

    # Create database record
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow('''
            INSERT INTO documents (user_email, filename, original_name, file_type, file_size, status)
            VALUES ($1, $2, $3, $4, $5, 'processing')
            RETURNING id, created_at
        ''', user_email, unique_filename, filename, file_type, file_size)

        document_id = row['id']
        created_at = row['created_at']

    # Trigger processing via admin-service
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{ADMIN_SERVICE_URL}/rag/ingest",
                json={
                    "document_id": document_id,
                    "file_path": file_path,
                    "file_type": file_type,
                    "original_name": filename
                },
                headers={
                    "X-User-Email": user_email,
                    "Content-Type": "application/json"
                },
                timeout=300.0  # 5 minutes for large documents
            )

            if response.status_code == 200:
                # Update status to ready
                async with pool.acquire() as conn:
                    await conn.execute('''
                        UPDATE documents SET status = 'ready' WHERE id = $1
                    ''', document_id)

                return {
                    "id": document_id,
                    "filename": unique_filename,
                    "original_name": filename,
                    "file_type": file_type,
                    "file_size": file_size,
                    "status": "ready",
                    "created_at": created_at
                }
            else:
                error_msg = f"Processing failed: {response.text}"
                async with pool.acquire() as conn:
                    await conn.execute('''
                        UPDATE documents SET status = 'error', error_message = $1 WHERE id = $2
                    ''', error_msg, document_id)

                return {
                    "id": document_id,
                    "filename": unique_filename,
                    "original_name": filename,
                    "file_type": file_type,
                    "file_size": file_size,
                    "status": "error",
                    "error_message": error_msg,
                    "created_at": created_at
                }

    except Exception as e:
        error_msg = str(e)
        logger.error(f"Error processing document: {e}")

        async with pool.acquire() as conn:
            await conn.execute('''
                UPDATE documents SET status = 'error', error_message = $1 WHERE id = $2
            ''', error_msg, document_id)

        return {
            "id": document_id,
            "filename": unique_filename,
            "original_name": filename,
            "file_type": file_type,
            "file_size": file_size,
            "status": "error",
            "error_message": error_msg,
            "created_at": created_at
        }


async def list_documents(user_email: str) -> List[Dict[str, Any]]:
    """Get all documents for a user."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch('''
            SELECT id, filename, original_name, file_type, file_size, status, error_message, created_at
            FROM documents
            WHERE user_email = $1
            ORDER BY created_at DESC
        ''', user_email)

        return [dict(row) for row in rows]


async def get_document(document_id: int, user_email: str) -> Optional[Dict[str, Any]]:
    """Get a document by ID, ensuring it belongs to the user."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow('''
            SELECT id, user_email, filename, original_name, file_type, file_size, status, error_message, created_at
            FROM documents
            WHERE id = $1 AND user_email = $2
        ''', document_id, user_email)

        if row:
            return dict(row)
        return None


async def get_document_status(document_id: int, user_email: str) -> Optional[Dict[str, Any]]:
    """Get the processing status of a document."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow('''
            SELECT id, status, error_message
            FROM documents
            WHERE id = $1 AND user_email = $2
        ''', document_id, user_email)

        if row:
            return dict(row)
        return None


async def delete_document(document_id: int, user_email: str) -> bool:
    """Delete a document and its chunks, ensuring it belongs to the user."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        # Get filename first
        row = await conn.fetchrow('''
            SELECT filename FROM documents WHERE id = $1 AND user_email = $2
        ''', document_id, user_email)

        if not row:
            return False

        filename = row['filename']

        # Delete from database (cascades to chunks)
        result = await conn.execute('''
            DELETE FROM documents WHERE id = $1 AND user_email = $2
        ''', document_id, user_email)

        if result == "DELETE 1":
            # Delete file from disk
            try:
                user_dir = get_user_upload_dir(user_email)
                file_path = os.path.join(user_dir, filename)
                if os.path.exists(file_path):
                    os.remove(file_path)
            except Exception as e:
                logger.error(f"Error deleting file: {e}")

            return True

        return False


async def get_document_chunk_count(document_id: int) -> int:
    """Get the number of chunks for a document."""
    pool = await get_pool()
    async with pool.acquire() as conn:
        count = await conn.fetchval('''
            SELECT COUNT(*) FROM document_chunks WHERE document_id = $1
        ''', document_id)

        return count or 0


def format_file_size(size_bytes: int) -> str:
    """Format file size for display."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    else:
        return f"{size_bytes / (1024 * 1024):.1f} MB"

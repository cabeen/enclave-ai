"""Documents router - document management routes for RAG."""

import logging

from fastapi import APIRouter, Request, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse

from ..auth import require_auth
from ..services import document_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/documents", tags=["documents"])

# Max file size: 10MB
MAX_FILE_SIZE = 10 * 1024 * 1024

# Allowed file types
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".doc", ".txt", ".md"}


@router.get("", response_class=HTMLResponse)
async def documents_page(request: Request):
    """Render the documents management page."""
    user = await require_auth(request)
    templates = request.app.state.templates

    # Get user's documents
    documents = await document_service.list_documents(user['email'])

    # Add formatted file sizes
    for doc in documents:
        doc['formatted_size'] = document_service.format_file_size(doc['file_size'] or 0)

    return templates.TemplateResponse("documents.html", {
        "request": request,
        "user": user,
        "documents": documents
    })


@router.post("/upload", response_class=HTMLResponse)
async def upload_document(
    request: Request,
    file: UploadFile = File(...)
):
    """Upload a document for processing."""
    user = await require_auth(request)
    templates = request.app.state.templates

    # Validate file extension
    filename = file.filename or "unknown"
    ext = "." + filename.split(".")[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        return templates.TemplateResponse("partials/document_row.html", {
            "request": request,
            "document": {
                "id": 0,
                "original_name": filename,
                "file_type": "unknown",
                "formatted_size": "N/A",
                "status": "error",
                "error_message": f"File type not allowed. Supported: {', '.join(ALLOWED_EXTENSIONS)}"
            },
            "error": True
        })

    # Read file content
    content = await file.read()

    # Validate file size
    if len(content) > MAX_FILE_SIZE:
        return templates.TemplateResponse("partials/document_row.html", {
            "request": request,
            "document": {
                "id": 0,
                "original_name": filename,
                "file_type": ext[1:],
                "formatted_size": document_service.format_file_size(len(content)),
                "status": "error",
                "error_message": f"File too large. Maximum size: {MAX_FILE_SIZE // (1024*1024)}MB"
            },
            "error": True
        })

    # Upload and process document
    result = await document_service.upload_document(user['email'], filename, content)

    result['formatted_size'] = document_service.format_file_size(result.get('file_size', 0))

    return templates.TemplateResponse("partials/document_row.html", {
        "request": request,
        "document": result
    })


@router.get("/{document_id}/status")
async def get_document_status(
    request: Request,
    document_id: int
):
    """Get the processing status of a document."""
    user = await require_auth(request)
    status = await document_service.get_document_status(document_id, user['email'])
    if not status:
        raise HTTPException(status_code=404, detail="Document not found")

    return status


@router.delete("/{document_id}", response_class=HTMLResponse)
async def delete_document(
    request: Request,
    document_id: int
):
    """Delete a document."""
    user = await require_auth(request)
    success = await document_service.delete_document(document_id, user['email'])
    if not success:
        raise HTTPException(status_code=404, detail="Document not found")

    # Return empty response for HTMX to remove the row
    return ""


@router.get("/api/list")
async def list_documents_api(request: Request):
    """API endpoint to get user's documents."""
    user = await require_auth(request)
    documents = await document_service.list_documents(user['email'])

    for doc in documents:
        doc['formatted_size'] = document_service.format_file_size(doc['file_size'] or 0)
        # Convert datetime to string
        if doc.get('created_at'):
            doc['created_at'] = doc['created_at'].isoformat()

    return {"documents": documents}

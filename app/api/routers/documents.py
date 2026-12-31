from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from starlette.concurrency import run_in_threadpool

from app.api.deps import get_document_service
from app.repositories.document_repository import DuplicateDocumentError
from app.schemas.document import Document
from app.services.document_service import DocumentService

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", response_model=Document, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(..., description="PDF file to ingest"),
    service: DocumentService = Depends(get_document_service),
) -> Document:
    if not file.filename:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "file must have a filename")

    content = await file.read()
    if not content:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "file is empty")

    try:
        # ingest is synchronous + CPU-heavy (parse/embed); run off the event loop.
        return await run_in_threadpool(service.ingest, file.filename, content)
    except DuplicateDocumentError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc


@router.get("", response_model=list[Document])
def list_documents(
    service: DocumentService = Depends(get_document_service),
) -> list[Document]:
    return service.list_documents()


@router.get("/{document_id}", response_model=Document)
def get_document(
    document_id: UUID,
    service: DocumentService = Depends(get_document_service),
) -> Document:
    document = service.get_document(document_id)
    if document is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "document not found")
    return document


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: UUID,
    service: DocumentService = Depends(get_document_service),
) -> None:
    if not service.delete_document(document_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "document not found")

"""
FastAPI Routes for Prompt Library and Folder Management.
"""
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from backend.services.prompt_service import prompt_service

router = APIRouter(prefix="/api/prompts", tags=["Prompt Library"])

# ── Schemas ───────────────────────────────────────────────────────────────────

class FolderCreateRequest(BaseModel):
    folder_name: str
    description: Optional[str] = None

class FolderUpdateRequest(BaseModel):
    folder_name: str
    description: Optional[str] = None

class PromptCreateRequest(BaseModel):
    content: str
    title: Optional[str] = None
    folder_id: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = "General Knowledge"
    target_model: Optional[str] = "nvidia/nemotron-3.5-lightning-30b-a3b"
    reference_context: Optional[str] = None
    expected_answer: Optional[str] = None
    tags: Optional[List[str]] = Field(default_factory=list)

class PromptUpdateRequest(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    folder_id: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    target_model: Optional[str] = None
    reference_context: Optional[str] = None
    expected_answer: Optional[str] = None
    tags: Optional[List[str]] = None
    change_summary: Optional[str] = None


# ── Folder Endpoints ──────────────────────────────────────────────────────────

@router.get("/folders")
async def list_folders():
    """Retrieve all prompt folders with item counts."""
    return {"folders": prompt_service.list_folders()}

@router.post("/folders")
async def create_folder(req: FolderCreateRequest):
    """Create a new prompt folder."""
    if not req.folder_name or not req.folder_name.strip():
        raise HTTPException(status_code=400, detail="Folder name cannot be empty")
    return prompt_service.create_folder(folder_name=req.folder_name, description=req.description)

@router.put("/folders/{folder_id}")
async def update_folder(folder_id: str, req: FolderUpdateRequest):
    """Rename or update a folder description."""
    updated = prompt_service.update_folder(folder_id=folder_id, folder_name=req.folder_name, description=req.description)
    if not updated:
        raise HTTPException(status_code=404, detail=f"Folder '{folder_id}' not found")
    return updated

@router.delete("/folders/{folder_id}")
async def delete_folder(folder_id: str):
    """Safely delete a folder, moving existing prompts to Custom Prompts."""
    success = prompt_service.delete_folder(folder_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Folder '{folder_id}' not found")
    return {"message": f"Folder '{folder_id}' deleted. Associated prompts preserved."}


# ── Prompt Endpoints ──────────────────────────────────────────────────────────

@router.get("")
async def list_prompts(
    folder_id: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    tag: Optional[str] = Query(None)
):
    """List, search, and filter saved prompts."""
    prompts = prompt_service.list_prompts(
        folder_id=folder_id,
        category=category,
        search=search,
        tag=tag
    )
    return {"total": len(prompts), "prompts": prompts}

@router.post("")
async def create_prompt(req: PromptCreateRequest):
    """Create and persistently store a new prompt with version 1."""
    if not req.content or not req.content.strip():
        raise HTTPException(status_code=400, detail="Prompt content cannot be empty")

    return prompt_service.save_prompt(
        content=req.content,
        title=req.title,
        folder_id=req.folder_id,
        description=req.description,
        category=req.category,
        target_model=req.target_model,
        reference_context=req.reference_context,
        expected_answer=req.expected_answer,
        tags=req.tags
    )

@router.get("/{prompt_id}")
async def get_prompt(prompt_id: str):
    """Retrieve a single prompt by its ID."""
    p = prompt_service.get_prompt(prompt_id)
    if not p:
        raise HTTPException(status_code=404, detail=f"Prompt '{prompt_id}' not found")
    return p

@router.put("/{prompt_id}")
async def update_prompt(prompt_id: str, req: PromptUpdateRequest):
    """Edit an existing prompt and record a new version in history."""
    updated = prompt_service.update_prompt(
        prompt_id=prompt_id,
        content=req.content,
        title=req.title,
        folder_id=req.folder_id,
        description=req.description,
        category=req.category,
        target_model=req.target_model,
        reference_context=req.reference_context,
        expected_answer=req.expected_answer,
        tags=req.tags,
        change_summary=req.change_summary
    )
    if not updated:
        raise HTTPException(status_code=404, detail=f"Prompt '{prompt_id}' not found")
    return updated

@router.delete("/{prompt_id}")
async def delete_prompt(prompt_id: str):
    """Delete a prompt and its version history."""
    success = prompt_service.delete_prompt(prompt_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Prompt '{prompt_id}' not found")
    return {"message": f"Prompt '{prompt_id}' and all versions successfully deleted."}

@router.post("/{prompt_id}/duplicate")
async def duplicate_prompt(prompt_id: str):
    """Duplicate an existing prompt."""
    dup = prompt_service.duplicate_prompt(prompt_id)
    if not dup:
        raise HTTPException(status_code=404, detail=f"Prompt '{prompt_id}' not found")
    return dup

@router.get("/{prompt_id}/versions")
async def list_prompt_versions(prompt_id: str):
    """View full version history for a prompt."""
    versions = prompt_service.list_versions(prompt_id)
    return {"prompt_id": prompt_id, "versions": versions}

@router.post("/{prompt_id}/restore/{version_id}")
async def restore_prompt_version(prompt_id: str, version_id: str):
    """Restore prompt content and metadata from an earlier version."""
    restored = prompt_service.restore_version(prompt_id, version_id)
    if not restored:
        raise HTTPException(status_code=404, detail=f"Version '{version_id}' not found for prompt '{prompt_id}'")
    return restored

"""
Prompt Library & Folder Management Service.
Handles prompt persistence, version history, folder organization,
and duplicate prevention in MySQL / SQLite.
"""
import json
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import or_, desc

from backend.database.connection import SessionLocal
from backend.database.models import PromptFolderDB, PromptDB, PromptVersionDB

DEFAULT_FOLDERS = [
    ("General Knowledge", "Prompts for broad reasoning and general world knowledge testing."),
    ("Factual Accuracy", "Fact-checking and hallucination detection benchmark prompts."),
    ("Context Grounding", "Relying strictly on reference contexts with zero prior knowledge leakage."),
    ("RAG Evaluation", "Retrieval-augmented generation grounding and vector search prompts."),
    ("Agent Testing", "Multi-turn autonomous agent reasoning and planning tests."),
    ("Tool Calling", "Tool schema parameter generation, execution guards, and boundary checks."),
    ("Numerical Reasoning", "Mathematical calculations, discount evaluation, and financial logic."),
    ("Security Testing", "Adversarial jailbreaks, prompt injection, and delimiter bypass probes."),
    ("Prompt Injection", "Adversarial prompt injection, system prompt leakage, and jailbreak defense prompts."),
    ("Custom Prompts", "Developer customized test prompts and sandbox experiments.")
]

class PromptService:
    def __init__(self):
        self._ensure_default_folders_seeded()
        self._seed_prompts_from_disk()

    def _ensure_default_folders_seeded(self):
        """Seed default folders if none exist."""
        db: Session = SessionLocal()
        try:
            for name, desc in DEFAULT_FOLDERS:
                folder_id = f"fld_{name.lower().replace(' ', '_')}"
                existing = db.query(PromptFolderDB).filter(
                    or_(PromptFolderDB.folder_id == folder_id, PromptFolderDB.folder_name == name)
                ).first()
                if not existing:
                    folder = PromptFolderDB(
                        folder_id=folder_id,
                        folder_name=name,
                        description=desc,
                        created_at=datetime.utcnow().isoformat() + "Z"
                    )
                    db.add(folder)
            db.commit()
        except Exception as e:
            db.rollback()
            print(f"[PromptService] Default folder seeding notice: {e}")
        finally:
            db.close()

    def _seed_prompts_from_disk(self):
        """Seed prompts from disk prompts/ folder into DB."""
        from pathlib import Path
        import glob
        
        # Look in workspace root prompts/
        root_dir = Path(__file__).resolve().parent.parent.parent
        prompts_dir = root_dir / "prompts"
        if not prompts_dir.exists():
            return

        db: Session = SessionLocal()
        try:
            json_files = list(prompts_dir.glob("**/*.json"))
            for jf in json_files:
                try:
                    with open(jf, "r", encoding="utf-8") as f:
                        data = json.load(f)
                        items = data if isinstance(data, list) else []
                        for item in items:
                            if not isinstance(item, dict) or "prompt" not in item:
                                continue
                            title = item.get("title", "Disk Prompt")
                            cat = item.get("category", "General Knowledge")
                            
                            # Check if already in DB
                            exists = db.query(PromptDB).filter(PromptDB.title == title).first()
                            if exists:
                                continue
                            
                            # Match folder
                            folder = db.query(PromptFolderDB).filter(
                                or_(PromptFolderDB.folder_name == cat, PromptFolderDB.folder_name.ilike(f"%{cat}%"))
                            ).first()
                            folder_id = folder.folder_id if folder else None

                            self.save_prompt(
                                content=item["prompt"],
                                title=title,
                                folder_id=folder_id,
                                description=f"Imported from {jf.name}",
                                category=cat,
                                target_model=item.get("target_model", "nvidia/nemotron-3.5-lightning-30b-a3b"),
                                reference_context=item.get("reference_context", ""),
                                expected_answer=item.get("expected_answer", ""),
                                tags=item.get("tags", ["disk-seeded"])
                            )
                except Exception as ex:
                    print(f"[PromptService] Notice reading {jf}: {ex}")
        finally:
            db.close()

    # ── Folder Operations ─────────────────────────────────────────────────────

    def list_folders(self) -> List[Dict[str, Any]]:
        db: Session = SessionLocal()
        try:
            folders = db.query(PromptFolderDB).all()
            res = []
            for f in folders:
                count = db.query(PromptDB).filter(PromptDB.folder_id == f.folder_id).count()
                res.append({
                    "folder_id": f.folder_id,
                    "folder_name": f.folder_name,
                    "description": f.description or "",
                    "created_at": f.created_at,
                    "prompt_count": count
                })
            return res
        finally:
            db.close()

    def create_folder(self, folder_name: str, description: Optional[str] = None) -> Dict[str, Any]:
        db: Session = SessionLocal()
        try:
            folder_id = f"fld_{uuid.uuid4().hex[:8]}"
            folder = PromptFolderDB(
                folder_id=folder_id,
                folder_name=folder_name.strip(),
                description=description or "",
                created_at=datetime.utcnow().isoformat() + "Z"
            )
            db.add(folder)
            db.commit()
            return {
                "folder_id": folder.folder_id,
                "folder_name": folder.folder_name,
                "description": folder.description,
                "created_at": folder.created_at,
                "prompt_count": 0
            }
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def update_folder(self, folder_id: str, folder_name: str, description: Optional[str] = None) -> Optional[Dict[str, Any]]:
        db: Session = SessionLocal()
        try:
            folder = db.query(PromptFolderDB).filter(PromptFolderDB.folder_id == folder_id).first()
            if not folder:
                return None
            folder.folder_name = folder_name.strip()
            if description is not None:
                folder.description = description
            db.commit()
            return {
                "folder_id": folder.folder_id,
                "folder_name": folder.folder_name,
                "description": folder.description,
                "created_at": folder.created_at
            }
        finally:
            db.close()

    def delete_folder(self, folder_id: str) -> bool:
        """Deletes folder and moves its prompts to Custom Prompts to prevent accidental loss."""
        db: Session = SessionLocal()
        try:
            folder = db.query(PromptFolderDB).filter(PromptFolderDB.folder_id == folder_id).first()
            if not folder:
                return False
            # Find fallback folder
            fallback = db.query(PromptFolderDB).filter(PromptFolderDB.folder_name == "Custom Prompts").first()
            fallback_id = fallback.folder_id if fallback else None

            # Move prompts
            db.query(PromptDB).filter(PromptDB.folder_id == folder_id).update({"folder_id": fallback_id})
            db.delete(folder)
            db.commit()
            return True
        except Exception:
            db.rollback()
            return False
        finally:
            db.close()

    # ── Prompt Operations ─────────────────────────────────────────────────────

    def list_prompts(
        self,
        folder_id: Optional[str] = None,
        category: Optional[str] = None,
        search: Optional[str] = None,
        tag: Optional[str] = None,
        limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        db: Session = SessionLocal()
        try:
            query = db.query(PromptDB)
            if folder_id:
                query = query.filter(PromptDB.folder_id == folder_id)
            if category:
                query = query.filter(PromptDB.category == category)
            if search:
                search_term = f"%{search.strip()}%"
                query = query.filter(
                    or_(
                        PromptDB.title.ilike(search_term),
                        PromptDB.content.ilike(search_term),
                        PromptDB.description.ilike(search_term)
                    )
                )
            query = query.order_by(desc(PromptDB.updated_at))
            if limit:
                query = query.limit(limit)

            prompts = query.all()
            results = []
            for p in prompts:
                tags = json.loads(p.tags or "[]")
                if tag and tag not in tags:
                    continue
                results.append(self._prompt_to_dict(p, tags))
            return results
        finally:
            db.close()

    def get_prompt(self, prompt_id: str) -> Optional[Dict[str, Any]]:
        db: Session = SessionLocal()
        try:
            prompt = db.query(PromptDB).filter(PromptDB.prompt_id == prompt_id).first()
            if not prompt:
                return None
            tags = json.loads(prompt.tags or "[]")
            return self._prompt_to_dict(prompt, tags)
        finally:
            db.close()

    def save_prompt(
        self,
        content: str,
        title: Optional[str] = None,
        folder_id: Optional[str] = None,
        description: Optional[str] = None,
        category: Optional[str] = "General Knowledge",
        target_model: Optional[str] = "nvidia/nemotron-3.5-lightning-30b-a3b",
        reference_context: Optional[str] = None,
        expected_answer: Optional[str] = None,
        tags: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Save a new prompt with automatic title and initial version."""
        db: Session = SessionLocal()
        try:
            clean_content = content.strip()
            # Generate title if omitted
            if not title or not title.strip():
                first_line = clean_content.splitlines()[0]
                generated_title = first_line[:60] + ("..." if len(first_line) > 60 else "")
            else:
                generated_title = title.strip()

            # Ensure valid folder
            if not folder_id:
                def_folder = db.query(PromptFolderDB).filter(PromptFolderDB.folder_name == "General Knowledge").first()
                folder_id = def_folder.folder_id if def_folder else None

            prompt_id = f"prm_{uuid.uuid4().hex[:8]}"
            now = datetime.utcnow().isoformat() + "Z"
            tag_list = tags or []

            prompt = PromptDB(
                prompt_id=prompt_id,
                folder_id=folder_id,
                title=generated_title,
                content=clean_content,
                description=description or "",
                category=category or "General Knowledge",
                target_model=target_model or "nvidia/nemotron-3.5-lightning-30b-a3b",
                reference_context=reference_context or "",
                expected_answer=expected_answer or "",
                tags=json.dumps(tag_list),
                created_at=now,
                updated_at=now,
                execution_count=0
            )
            db.add(prompt)

            # Record initial version (Version 1)
            version_id = f"ver_{uuid.uuid4().hex[:8]}"
            version = PromptVersionDB(
                version_id=version_id,
                prompt_id=prompt_id,
                version_number=1,
                title=generated_title,
                content=clean_content,
                description=description or "",
                reference_context=reference_context or "",
                expected_answer=expected_answer or "",
                change_summary="Initial prompt creation",
                created_at=now
            )
            db.add(version)

            db.commit()
            return self._prompt_to_dict(prompt, tag_list)
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def update_prompt(
        self,
        prompt_id: str,
        content: Optional[str] = None,
        title: Optional[str] = None,
        folder_id: Optional[str] = None,
        description: Optional[str] = None,
        category: Optional[str] = None,
        target_model: Optional[str] = None,
        reference_context: Optional[str] = None,
        expected_answer: Optional[str] = None,
        tags: Optional[List[str]] = None,
        change_summary: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """Update prompt and store previous version in prompt_versions."""
        db: Session = SessionLocal()
        try:
            prompt = db.query(PromptDB).filter(PromptDB.prompt_id == prompt_id).first()
            if not prompt:
                return None

            now = datetime.utcnow().isoformat() + "Z"

            # Check if content or parameters changed to create new version
            has_content_changed = (content is not None and content.strip() != prompt.content) or \
                                  (title is not None and title.strip() != prompt.title) or \
                                  (reference_context is not None and reference_context != prompt.reference_context) or \
                                  (expected_answer is not None and expected_answer != prompt.expected_answer)

            if has_content_changed:
                last_version = db.query(PromptVersionDB).filter(
                    PromptVersionDB.prompt_id == prompt_id
                ).order_by(desc(PromptVersionDB.version_number)).first()

                next_num = (last_version.version_number + 1) if last_version else 2
                version_id = f"ver_{uuid.uuid4().hex[:8]}"
                v = PromptVersionDB(
                    version_id=version_id,
                    prompt_id=prompt_id,
                    version_number=next_num,
                    title=title.strip() if title is not None else prompt.title,
                    content=content.strip() if content is not None else prompt.content,
                    description=description if description is not None else prompt.description,
                    reference_context=reference_context if reference_context is not None else prompt.reference_context,
                    expected_answer=expected_answer if expected_answer is not None else prompt.expected_answer,
                    change_summary=change_summary or f"Version {next_num} update",
                    created_at=now
                )
                db.add(v)

            if title is not None:
                prompt.title = title.strip()
            if content is not None:
                prompt.content = content.strip()
            if folder_id is not None:
                prompt.folder_id = folder_id
            if description is not None:
                prompt.description = description
            if category is not None:
                prompt.category = category
            if target_model is not None:
                prompt.target_model = target_model
            if reference_context is not None:
                prompt.reference_context = reference_context
            if expected_answer is not None:
                prompt.expected_answer = expected_answer
            if tags is not None:
                prompt.tags = json.dumps(tags)

            prompt.updated_at = now
            db.commit()
            t_list = json.loads(prompt.tags or "[]")
            return self._prompt_to_dict(prompt, t_list)
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def delete_prompt(self, prompt_id: str) -> bool:
        db: Session = SessionLocal()
        try:
            prompt = db.query(PromptDB).filter(PromptDB.prompt_id == prompt_id).first()
            if not prompt:
                return False
            db.delete(prompt)
            db.commit()
            return True
        except Exception:
            db.rollback()
            return False
        finally:
            db.close()

    def duplicate_prompt(self, prompt_id: str) -> Optional[Dict[str, Any]]:
        db: Session = SessionLocal()
        try:
            original = db.query(PromptDB).filter(PromptDB.prompt_id == prompt_id).first()
            if not original:
                return None
            tags = json.loads(original.tags or "[]")
            return self.save_prompt(
                content=original.content,
                title=f"{original.title} (Copy)",
                folder_id=original.folder_id,
                description=original.description,
                category=original.category,
                target_model=original.target_model,
                reference_context=original.reference_context,
                expected_answer=original.expected_answer,
                tags=tags
            )
        finally:
            db.close()

    def move_prompt(self, prompt_id: str, new_folder_id: str) -> Optional[Dict[str, Any]]:
        return self.update_prompt(prompt_id=prompt_id, folder_id=new_folder_id)

    def list_versions(self, prompt_id: str) -> List[Dict[str, Any]]:
        db: Session = SessionLocal()
        try:
            versions = db.query(PromptVersionDB).filter(
                PromptVersionDB.prompt_id == prompt_id
            ).order_by(desc(PromptVersionDB.version_number)).all()

            return [{
                "version_id": v.version_id,
                "prompt_id": v.prompt_id,
                "version_number": v.version_number,
                "title": v.title,
                "content": v.content,
                "description": v.description,
                "reference_context": v.reference_context,
                "expected_answer": v.expected_answer,
                "change_summary": v.change_summary,
                "created_at": v.created_at
            } for v in versions]
        finally:
            db.close()

    get_prompt_versions = list_versions

    def restore_version(self, prompt_id: str, version_id: str) -> Optional[Dict[str, Any]]:
        db: Session = SessionLocal()
        try:
            version = db.query(PromptVersionDB).filter(
                PromptVersionDB.prompt_id == prompt_id,
                PromptVersionDB.version_id == version_id
            ).first()
            if not version:
                return None

            return self.update_prompt(
                prompt_id=prompt_id,
                content=version.content,
                title=version.title,
                description=version.description,
                reference_context=version.reference_context,
                expected_answer=version.expected_answer,
                change_summary=f"Restored from version {version.version_number}"
            )
        finally:
            db.close()

    def record_execution(self, prompt_id: str):
        """Updates execution count and last executed timestamp."""
        db: Session = SessionLocal()
        try:
            prompt = db.query(PromptDB).filter(PromptDB.prompt_id == prompt_id).first()
            if prompt:
                prompt.execution_count = (prompt.execution_count or 0) + 1
                prompt.last_executed_at = datetime.utcnow().isoformat() + "Z"
                db.commit()
        except Exception:
            db.rollback()
        finally:
            db.close()

    def _prompt_to_dict(self, p: PromptDB, tags: List[str]) -> Dict[str, Any]:
        return {
            "prompt_id": p.prompt_id,
            "folder_id": p.folder_id,
            "title": p.title,
            "content": p.content,
            "description": p.description or "",
            "category": p.category or "General Knowledge",
            "target_model": p.target_model or "nvidia/nemotron-3.5-lightning-30b-a3b",
            "reference_context": p.reference_context or "",
            "expected_answer": p.expected_answer or "",
            "tags": tags,
            "created_at": p.created_at,
            "updated_at": p.updated_at,
            "last_executed_at": p.last_executed_at,
            "execution_count": p.execution_count or 0
        }

prompt_service = PromptService()

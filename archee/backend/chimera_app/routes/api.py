from fastapi import APIRouter, HTTPException
from typing import Any
from pydantic import BaseModel

from app.models.cartridge import PersonaCartridge, PersonaDraft
from app.services.forge import CartridgeForge

router = APIRouter(prefix="/api")


class DraftBody(BaseModel):
    name: str = ""
    identifier: str = ""
    summary: str = ""
    description: str = ""
    aliases: list[str] = []
    core_values: list[str] = []
    motivations: list[str] = []
    strengths: list[str] = []
    limitations: list[str] = []
    goals: list[str] = []
    boundaries: list[str] = []
    communication_style: str = ""
    tone: list[str] = []
    vocabulary_preferences: list[str] = []
    response_tendencies: list[str] = []
    formatting_preferences: list[str] = []
    preferences: dict[str, Any] = {}
    behavior_rules: list[str] = []


def _serialize_warnings(warnings):
    return [{"code": w.code.value, "field": w.field, "message": w.message} for w in warnings]


@router.get("/health")
async def health():
    return {"status": "ok", "app": "CHIMERA"}


@router.post("/validate")
async def validate_draft(body: DraftBody):
    draft = PersonaDraft(**body.model_dump())
    result, _ = CartridgeForge.validate(draft)
    return {
        "valid": result.valid,
        "errors": [
            {"code": e.code.value, "field": e.field, "message": e.message}
            for e in result.errors
        ],
        "warnings": _serialize_warnings(result.warnings),
    }


@router.post("/forge")
async def forge_cartridge(body: DraftBody):
    draft = PersonaDraft(**body.model_dump())
    result = CartridgeForge.forge(draft)
    if result.success:
        return {
            "success": True,
            "cartridge": result.cartridge.to_dict(),
            "warnings": _serialize_warnings(result.warnings),
        }
    raise HTTPException(
        status_code=400,
        detail={
            "error": result.error.code.value if result.error else "UNKNOWN",
            "message": result.error.message if result.error else "Forge failed",
            "detail": result.error.detail if result.error else "",
            "warnings": _serialize_warnings(result.warnings),
        },
    )


@router.get("/schema")
async def cartridge_schema():
    return PersonaCartridge.schema()

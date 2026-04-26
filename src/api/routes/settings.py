"""System and user settings routes."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config.database import get_async_session
from src.api.dependencies import get_current_user, require_admin
from src.models import SystemSetting, User

router = APIRouter(prefix="/api/v1/settings", tags=["Settings"])


@router.get("/")
async def get_all_settings(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Get all system settings."""
    result = await db.execute(select(SystemSetting))
    settings = result.scalars().all()
    return {s.key: s.value for s in settings}


@router.get("/{key}")
async def get_setting(
    key: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Get a specific setting."""
    result = await db.execute(select(SystemSetting).where(SystemSetting.key == key))
    setting = result.scalar_one_or_none()
    if not setting:
        raise HTTPException(status_code=404, detail="Setting not found")
    return {"key": setting.key, "value": setting.value, "description": setting.description}


@router.put("/{key}")
async def update_setting(
    key: str,
    body: dict,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Update a system setting (admin only)."""
    result = await db.execute(select(SystemSetting).where(SystemSetting.key == key))
    setting = result.scalar_one_or_none()
    if not setting:
        setting = SystemSetting(key=key, value=body.get("value"), description=body.get("description", ""))
        db.add(setting)
    else:
        setting.value = body.get("value", setting.value)
        setting.updated_by = admin.id
    await db.commit()
    return {"detail": "Setting updated"}


@router.get("/user", tags=["User Preferences"])
async def get_user_preferences(user: User = Depends(get_current_user)):
    """Get current user's preferences."""
    return user.preferences or {}


@router.put("/user", tags=["User Preferences"])
async def update_user_preferences(
    body: dict,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Update current user's preferences."""
    user.preferences = {**(user.preferences or {}), **body}
    await db.commit()
    return {"detail": "Preferences updated", "preferences": user.preferences}

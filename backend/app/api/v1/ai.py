"""AI assistant endpoints: chat, confirmations, marketing, history."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select

from app.ai import agent
from app.ai import config as ai_config
from app.api.deps import get_ctx, require
from app.core.permissions import Permission
from app.models.ai import AIConversation, AIMessage
from app.schemas.platform import AIAskIn, AIAskOut, MarketingIn
from app.services import subscriptions
from app.services.context import Ctx

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/status")
def status(ctx: Ctx = Depends(get_ctx)) -> dict:
    cfg = ai_config.load_config(ctx.session)
    usage = subscriptions.usage_for(ctx.session, ctx.workspace_id, "ai_requests_per_month")
    plan = subscriptions.current_plan(ctx.session, ctx.workspace_id)
    limit = (plan.limits or {}).get("ai_requests_per_month")
    return {
        "enabled": cfg.enabled,
        "provider": cfg.provider,
        "model": cfg.model,
        "can_use": ctx.can(Permission.AI_USE),
        "can_market": ctx.can(Permission.AI_MARKETING),
        "usage": usage,
        "limit": limit,
        "message": None if cfg.enabled else (
            "ميزات الذكاء الاصطناعي غير مفعّلة على السيرفر. باقي النظام شغال عادي. "
            "لتفعيلها ضيف مفتاح المزود في إعدادات الإدارة."
        ),
    }


@router.post("/chat", response_model=AIAskOut)
def chat(payload: AIAskIn, ctx: Ctx = Depends(require(Permission.AI_USE))):
    result = agent.run(
        ctx, message=payload.message, conversation_id=payload.conversation_id, channel="miniapp"
    )
    return AIAskOut(**result)


@router.get("/pending")
def pending(ctx: Ctx = Depends(require(Permission.AI_USE))) -> dict:
    actions = agent.pending_actions(ctx)
    return {
        "items": [
            {
                "id": a.id,
                "tool": a.tool_name,
                "preview": a.preview,
                "status": a.status,
                "expires_at": a.expires_at,
            }
            for a in actions
        ]
    }


@router.post("/confirm/{action_id}")
def confirm(action_id: str, ctx: Ctx = Depends(require(Permission.AI_USE))) -> dict:
    result = agent.confirm(ctx, action_id)
    return {"ok": True, "reply": result["reply"], "result": result["result"]}


@router.post("/cancel/{action_id}")
def cancel(action_id: str, ctx: Ctx = Depends(require(Permission.AI_USE))) -> dict:
    action = agent.cancel(ctx, action_id)
    return {"ok": True, "status": action.status}


@router.post("/marketing")
def marketing(payload: MarketingIn, ctx: Ctx = Depends(require(Permission.AI_MARKETING))) -> dict:
    return agent.generate_marketing(ctx, **payload.model_dump())


@router.get("/conversations")
def conversations(ctx: Ctx = Depends(require(Permission.AI_USE))) -> dict:
    rows = ctx.session.execute(
        select(AIConversation).where(AIConversation.workspace_id == ctx.workspace_id)
        .order_by(AIConversation.created_at.desc()).limit(30)
    ).scalars().all()
    return {
        "items": [
            {"id": c.id, "title": c.title, "channel": c.channel, "created_at": c.created_at}
            for c in rows
        ]
    }


@router.get("/conversations/{conversation_id}")
def conversation_messages(
    conversation_id: str, ctx: Ctx = Depends(require(Permission.AI_USE))
) -> dict:
    rows = ctx.session.execute(
        select(AIMessage).where(AIMessage.conversation_id == conversation_id)
        .order_by(AIMessage.created_at)
    ).scalars().all()
    return {
        "items": [
            {"id": m.id, "role": m.role, "content": m.content, "created_at": m.created_at}
            for m in rows
            if m.role in {"user", "assistant"}
        ]
    }

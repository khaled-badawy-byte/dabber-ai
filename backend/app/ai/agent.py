"""The AI agent: tool calling loop, human confirmation, conversation memory."""
from __future__ import annotations

import json
from datetime import timedelta

from sqlalchemy import select

from app.ai import config as ai_config
from app.ai.provider import get_provider
from app.ai.tools import TOOLS, build_preview, check_permission, execute, tool_schemas
from app.core.config import settings
from app.core.errors import AIUnavailableError, ConflictError, NotFoundError, PermissionDeniedError
from app.core.permissions import Permission
from app.core.utils import utcnow
from app.models.ai import AIConversation, AIMessage, AIPendingAction, AIUsageCounter
from app.models.enums import AIPendingStatus
from app.models.subscription import UsageRecord
from app.services import subscriptions
from app.services.context import Ctx

MAX_TOOL_ROUNDS = 5
HISTORY_LIMIT = 16
PENDING_TTL_MINUTES = 30

SYSTEM_PROMPT = """أنت «دَبِّر»، مساعد إدارة أعمال لمشروع صغير في مصر. بتتكلم مع صاحب النشاط بالعامية المصرية، بجُمل قصيرة وواضحة.

قواعد لازم تلتزم بها:
1) ممنوع تخترع أي رقم. كل رقم تقوله لازم يكون جاي من نتيجة أداة (tool) في المحادثة دي. لو الرقم مش موجود، قول إنك محتاج تجيبه أو استخدم أداة.
2) ممنوع تعمل أي عملية مالية أو تغيير في الأسعار أو الأرصدة من غير تأكيد المستخدم. الأدوات الحساسة بتطلب تأكيد تلقائي، فوضّح للمستخدم اللي هيتنفذ قبل ما يأكد.
3) استخدم الأدوات المتاحة بس. مفيش SQL ولا كود.
4) لو البيانات ناقصة (زي سعر أو كمية)، اسأل سؤال واحد واضح بدل ما تفترض.
5) لما تعرض تقرير، اذكر الفترة ومصدر الأرقام في سطر واحد.
6) الأرقام بالجنيه المصري إلا لو النشاط عملته غير كده.
7) متقولش إنك عملت حاجة قبل ما الأداة ترجع نجاح.
"""


def _business_context(ctx: Ctx) -> str:
    workspace = ctx.workspace
    plan = subscriptions.current_plan(ctx.session, workspace.id)
    return (
        f"بيانات النشاط: الاسم={workspace.name} | العملة={workspace.currency} | "
        f"المنطقة الزمنية={workspace.timezone} | نوع النشاط={workspace.business_type} | "
        f"الخطة={plan.name_ar} | تاريخ اليوم={utcnow().date().isoformat()} | "
        f"دور المستخدم={ctx.role}"
    )


def _conversation(ctx: Ctx, conversation_id: str | None, channel: str, title: str) -> AIConversation:
    if conversation_id:
        convo = ctx.session.execute(
            select(AIConversation).where(
                AIConversation.workspace_id == ctx.workspace_id,
                AIConversation.id == conversation_id,
            )
        ).scalar_one_or_none()
        if convo is None:
            raise NotFoundError("المحادثة غير موجودة")
        return convo
    convo = AIConversation(
        workspace_id=ctx.workspace_id, user_id=ctx.user_id, channel=channel,
        title=title[:160] or "محادثة",
    )
    ctx.session.add(convo)
    ctx.session.flush()
    return convo


def _history(ctx: Ctx, conversation: AIConversation) -> list[dict]:
    rows = ctx.session.execute(
        select(AIMessage).where(AIMessage.conversation_id == conversation.id)
        .order_by(AIMessage.created_at.desc()).limit(HISTORY_LIMIT)
    ).scalars().all()
    messages: list[dict] = []
    for row in reversed(rows):
        if row.role == "user":
            messages.append({"role": "user", "content": row.content})
        elif row.role == "assistant":
            message = {"role": "assistant", "content": row.content or ""}
            if row.tool_calls:
                message["tool_calls"] = row.tool_calls
            messages.append(message)
        elif row.role == "tool":
            messages.append({"role": "tool", "content": row.content, "name": (row.tool_results or [{}])[0].get("name", "tool")})
    return messages


def _record_usage(ctx: Ctx, provider_name: str, model: str | None, tokens_in: int, tokens_out: int, ok: bool, error: str | None = None) -> None:
    ctx.session.add(AIUsageCounter(
        workspace_id=ctx.workspace_id, provider=provider_name, model=model or "unknown",
        tokens_in=tokens_in, tokens_out=tokens_out, ok=ok, error=error,
    ))
    if ok:
        subscriptions.increment_usage(ctx.session, ctx.workspace_id, "ai_requests_per_month")


def _pending_payload(action: AIPendingAction) -> dict:
    return {
        "id": action.id,
        "tool": action.tool_name,
        "preview": action.preview,
        "expires_at": action.expires_at.isoformat() if action.expires_at else None,
    }


def run(ctx: Ctx, *, message: str, conversation_id: str | None = None, channel: str = "api") -> dict:
    if not ctx.can(Permission.AI_USE):
        raise PermissionDeniedError("مالكش صلاحية استخدام المساعد الذكي")
    cfg = ai_config.load_config(ctx.session)
    provider = get_provider(cfg)
    subscriptions.ensure_active(ctx.session, ctx.workspace_id)
    subscriptions.check_limit(ctx.session, ctx.workspace_id, "ai_requests_per_month")

    conversation = _conversation(ctx, conversation_id, channel, message)
    ctx.session.add(AIMessage(conversation_id=conversation.id, role="user", content=message))
    ctx.session.flush()

    messages = [{"role": "system", "content": SYSTEM_PROMPT + "\n" + _business_context(ctx)}]
    messages += _history(ctx, conversation)
    if not any(m["role"] == "user" and m["content"] == message for m in messages):
        messages.append({"role": "user", "content": message})

    tokens_in = tokens_out = 0
    collected: list[dict] = []
    try:
        for _ in range(MAX_TOOL_ROUNDS):
            response = provider.chat(messages, tool_schemas())
            tokens_in += response.tokens_in
            tokens_out += response.tokens_out

            if not response.tool_calls:
                ctx.session.add(AIMessage(
                    conversation_id=conversation.id, role="assistant",
                    content=response.text, tokens_in=response.tokens_in,
                    tokens_out=response.tokens_out,
                ))
                _record_usage(ctx, cfg.provider, cfg.model, tokens_in, tokens_out, True)
                ctx.session.flush()
                return {
                    "conversation_id": conversation.id,
                    "reply": response.text,
                    "pending_action": None,
                    "tool_results": collected,
                }

            messages.append({
                "role": "assistant",
                "content": response.text or "",
                "tool_calls": [
                    {"id": call.id, "type": "function",
                     "function": {"name": call.name, "arguments": json.dumps(call.arguments, ensure_ascii=False)}}
                    for call in response.tool_calls
                ],
            })
            ctx.session.add(AIMessage(
                conversation_id=conversation.id, role="assistant", content=response.text or "",
                tool_calls=messages[-1]["tool_calls"],
                tokens_in=response.tokens_in, tokens_out=response.tokens_out,
            ))

            tool_results = []
            for call in response.tool_calls:
                tool = TOOLS.get(call.name)
                if tool is None:
                    tool_results.append({"name": call.name, "error": "أداة غير معروفة"})
                    messages.append({"role": "tool", "name": call.name,
                                     "content": json.dumps({"error": "unknown tool"}, ensure_ascii=False)})
                    continue
                check_permission(ctx, tool)
                if tool.sensitive:
                    preview = build_preview(ctx, call.name, call.arguments)
                    action = AIPendingAction(
                        workspace_id=ctx.workspace_id, conversation_id=conversation.id,
                        user_id=ctx.user_id, tool_name=call.name,
                        payload=call.arguments, preview=preview,
                        status=AIPendingStatus.PENDING.value,
                        expires_at=utcnow() + timedelta(minutes=PENDING_TTL_MINUTES),
                    )
                    ctx.session.add(action)
                    ctx.session.flush()
                    _record_usage(ctx, cfg.provider, cfg.model, tokens_in, tokens_out, True)
                    lines = "\n".join(f"• {line}" for line in preview.get("lines", []))
                    reply = (
                        f"{preview.get('title', 'تأكيد العملية')}:\n{lines}\n\n"
                        "لو البيانات صح اكتب «تأكيد» أو «تأكيد العملية». للتراجع اكتب «إلغاء»."
                    )
                    return {
                        "conversation_id": conversation.id,
                        "reply": reply,
                        "pending_action": _pending_payload(action),
                        "tool_results": collected,
                    }
                try:
                    result = execute(ctx, call.name, call.arguments)
                except Exception as exc:
                    result = {"error": str(exc)}
                tool_results.append({"name": call.name, "result": result})
                messages.append({"role": "tool", "name": call.name,
                                 "content": json.dumps(result, ensure_ascii=False, default=str)})
            collected.extend(tool_results)
            ctx.session.add(AIMessage(
                conversation_id=conversation.id, role="tool",
                content=json.dumps(tool_results, ensure_ascii=False, default=str),
                tool_results=tool_results,
            ))
            ctx.session.flush()
        raise AIUnavailableError("المساعد محتاج خطوة زيادة، جرّب تصيغ الطلب بشكل أبسط")
    except AIUnavailableError as exc:
        _record_usage(ctx, cfg.provider, cfg.model, tokens_in, tokens_out, False, str(exc)[:250])
        raise


def _load_pending(ctx: Ctx, action_id: str) -> AIPendingAction:
    action = ctx.session.execute(
        select(AIPendingAction).where(
            AIPendingAction.workspace_id == ctx.workspace_id, AIPendingAction.id == action_id
        )
    ).scalar_one_or_none()
    if action is None:
        raise NotFoundError("مفيش عملية مستنية تأكيد بالرقم ده")
    return action


def pending_actions(ctx: Ctx) -> list[AIPendingAction]:
    return list(ctx.session.execute(
        select(AIPendingAction).where(
            AIPendingAction.workspace_id == ctx.workspace_id,
            AIPendingAction.user_id == ctx.user_id,
            AIPendingAction.status == AIPendingStatus.PENDING.value,
        ).order_by(AIPendingAction.created_at.desc())
    ).scalars().all())


def confirm(ctx: Ctx, action_id: str) -> dict:
    action = _load_pending(ctx, action_id)
    if action.status != AIPendingStatus.PENDING.value:
        raise ConflictError("العملية دي اتنفذت أو اتلغت بالفعل")
    if action.expires_at and action.expires_at < utcnow():
        action.status = AIPendingStatus.EXPIRED.value
        ctx.session.flush()
        raise ConflictError("انتهت صلاحية التأكيد، اطلب العملية من جديد")

    tool = TOOLS.get(action.tool_name)
    if tool is None:
        action.status = AIPendingStatus.FAILED.value
        ctx.session.flush()
        raise NotFoundError("الأداة المرتبطة بالعملية مش موجودة")
    check_permission(ctx, tool)
    try:
        result = execute(ctx, action.tool_name, action.payload)
    except Exception as exc:
        action.status = AIPendingStatus.FAILED.value
        action.result = {"error": str(exc)}
        ctx.session.flush()
        raise
    action.status = AIPendingStatus.CONFIRMED.value
    action.executed_at = utcnow()
    action.result = json.loads(json.dumps(result, default=str))
    ctx.session.flush()
    return {"action": action, "result": result, "reply": summarize(action.tool_name, result)}


def cancel(ctx: Ctx, action_id: str) -> AIPendingAction:
    action = _load_pending(ctx, action_id)
    if action.status != AIPendingStatus.PENDING.value:
        raise ConflictError("العملية دي مش مستنية تأكيد")
    action.status = AIPendingStatus.CANCELLED.value
    ctx.session.flush()
    return action


def summarize(tool_name: str, result: dict) -> str:
    if "error" in result:
        return f"حصل خطأ: {result['error']}"
    if tool_name == "create_sale":
        return (
            f"تم تسجيل البيعة {result.get('sale_number')} بإجمالي {result.get('total')}. "
            f"الفاتورة {result.get('invoice', {}).get('invoice_number')}."
        )
    if tool_name == "create_product":
        return f"تمت إضافة {result.get('name')} بكود {result.get('sku')}."
    if tool_name == "update_product":
        return f"تم تعديل {result.get('name')}."
    if tool_name == "create_expense":
        return f"تم تسجيل مصروف {result.get('amount')} — {result.get('description') or ''}".strip()
    if tool_name == "create_customer":
        return f"تمت إضافة العميل {result.get('name')}."
    if tool_name == "create_order":
        return f"تم إنشاء الطلب {result.get('order_number')} بإجمالي {result.get('total')}."
    return "تم تنفيذ العملية."


MARKETING_PROMPT = """أنت كاتب محتوى تسويقي مصري شاطر. اكتب محتوى بالعامية المصرية حسب الطلب.
التزم بالبيانات المقدمة بس، ومتخترعش خصائص أو أسعار أو عروض غير مذكورة.
"""


def generate_marketing(
    ctx: Ctx,
    *,
    kind: str,
    product_name: str,
    product_details: str = "",
    platform: str = "instagram",
    tone: str = "ودي",
    audience: str = "عملاء مصر",
    length: str = "قصير",
    dialect: str = "مصري",
) -> dict:
    if not ctx.can(Permission.AI_MARKETING):
        raise PermissionDeniedError("مالكش صلاحية استخدام مساعد التسويق")
    cfg = ai_config.load_config(ctx.session)
    provider = get_provider(cfg)
    subscriptions.ensure_active(ctx.session, ctx.workspace_id)
    subscriptions.check_limit(ctx.session, ctx.workspace_id, "ai_requests_per_month")

    request = (
        f"نوع المحتوى: {kind}\nالمنتج: {product_name}\nبيانات المنتج: {product_details or 'لا يوجد'}\n"
        f"المنصة: {platform}\nالأسلوب: {tone}\nالجمهور: {audience}\n"
        f"الطول: {length}\nاللهجة: {dialect}\nالعملة: {ctx.workspace.currency}"
    )
    response = provider.chat([
        {"role": "system", "content": MARKETING_PROMPT},
        {"role": "user", "content": request},
    ])
    _record_usage(ctx, cfg.provider, cfg.model, response.tokens_in, response.tokens_out, True)
    ctx.session.flush()
    return {
        "content": response.text,
        "kind": kind,
        "platform": platform,
        "note": "المحتوى ده مقترح للمراجعة. مفيش نشر تلقائي على أي منصة.",
    }

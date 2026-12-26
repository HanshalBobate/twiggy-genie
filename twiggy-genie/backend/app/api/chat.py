from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.orchestrator import GenieOrchestrator, stream_turn_sse
from app.agent.schemas import ChatRequest, ChatResponse, ChatSessionOut
from app.agent.tool_executor import MCPToolExecutor
from app.auth.dependencies import get_current_user
from app.database import get_db
from app.models.chat import ChatSession
from app.models.user import User

router = APIRouter(prefix="/api/chat", tags=["chat"])
_orchestrator = GenieOrchestrator()


def get_orchestrator() -> GenieOrchestrator:
    return _orchestrator


def _extract_bearer_token(request: Request) -> str:
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    return ""


@router.post("", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    orchestrator: GenieOrchestrator = Depends(get_orchestrator),
):
    if payload.session_id:
        session = db.get(ChatSession, payload.session_id)
        if session is None or session.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chat session not found.",
            )
    else:
        session = ChatSession(
            user_id=current_user.id,
            title=payload.message[:80],
        )
        db.add(session)
        db.commit()
        db.refresh(session)

    token = _extract_bearer_token(request)
    executor = MCPToolExecutor(bearer_token=token)

    if payload.stream:
        return StreamingResponse(
            stream_turn_sse(orchestrator, db, session, payload.message, executor),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
    return await orchestrator.run_turn(db, session, payload.message, executor)


@router.get("/sessions", response_model=list[ChatSessionOut])
def list_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ChatSession]:
    return list(
        db.scalars(
            select(ChatSession)
            .where(ChatSession.user_id == current_user.id)
            .order_by(ChatSession.updated_at.desc())
        ).all()
    )


@router.get("/sessions/{session_id}", response_model=ChatSessionOut)
def get_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatSession:
    session = db.get(ChatSession, session_id)
    if session is None or session.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat session not found.",
        )
    return session


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    session = db.get(ChatSession, session_id)
    if session is None or session.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat session not found.",
        )
    db.delete(session)
    db.commit()

from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.logging import request_id_var
from app.core.security import CurrentPrincipal
from app.schemas.ask import AskRequest, AskResponse
from app.schemas.errors import ApiErrorBody
from app.services.ask_service import AskService, get_ask_service

router = APIRouter(
    prefix="/ask",
    tags=["Ask"],
    responses={code: {"model": ApiErrorBody} for code in (400, 401, 503)},
)


@router.post("")
async def ask(
    body: AskRequest,
    principal: CurrentPrincipal,
    service: Annotated[AskService, Depends(get_ask_service)],
) -> AskResponse:
    """Any logged-in user. Answers from approved documents and lists the sources."""
    result = await service.answer(
        question=body.question,
        principal=principal,
        course_id=body.course_id,
        session_id=body.session_id,
    )
    return AskResponse(
        answer=result.answer,
        sources=result.sources,
        grounded=result.grounded,
        session_id=result.session_id,
        request_id=request_id_var.get(),
    )

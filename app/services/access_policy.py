from qdrant_client import models

from app.core.errors import ApiError
from app.schemas.retrieval import AuthenticatedPrincipal


def validate_course_scope(
    principal: AuthenticatedPrincipal,
    course_id: str | None,
) -> None:
    if course_id is not None and course_id not in principal.allowed_course_ids:
        raise ApiError(
            status=403,
            code="COURSE_ACCESS_DENIED",
            message="You do not have access to the requested course.",
        )


def build_access_filter(
    principal: AuthenticatedPrincipal,
    course_id: str | None = None,
) -> models.Filter:
    validate_course_scope(principal, course_id)

    if not principal.allowed_visibilities:
        raise PermissionError("User has no authorized document visibility.")

    # When course_id is specified, use only that course
    # plus globally available documents.
    course_ids = [course_id] if course_id is not None else principal.allowed_course_ids

    course_conditions: list[models.Condition] = []

    if course_ids:
        course_conditions.append(
            models.FieldCondition(
                key="course_id",
                match=models.MatchAny(any=course_ids),
            )
        )

    # Include chunks whose course_id is null or empty (global documents).
    course_conditions.append(models.IsEmptyCondition(is_empty=models.PayloadField(key="course_id")))

    return models.Filter(
        must=[
            models.FieldCondition(
                key="is_active",
                match=models.MatchValue(value=True),
            ),
            models.FieldCondition(
                key="visibility",
                match=models.MatchAny(any=principal.allowed_visibilities),
            ),
        ],
        should=course_conditions,
    )

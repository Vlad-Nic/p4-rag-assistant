from qdrant_client import models

from app.schemas.retrieval import AuthenticatedPrincipal


def build_access_filter(principal: AuthenticatedPrincipal) -> models.Filter:
    if not principal.allowed_visibilities:
        raise PermissionError("User has no authorized document visibility.")

    course_conditions: list[models.Condition] = []

    if principal.allowed_course_ids:
        course_conditions.append(
            models.FieldCondition(
                key="course_id",
                match=models.MatchAny(any=principal.allowed_course_ids),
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

from qdrant_client import models

from app.schemas.retrieval import AuthenticatedPrincipal


def build_access_filter(
    principal: AuthenticatedPrincipal,
) -> models.Filter:
    """
    Build a Qdrant filter using trusted authorization information.

    A document is accessible when it is active, has an allowed visibility,
    and belongs to one of the user's courses or is globally available.
    """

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

    # Include chunks whose course_id is null or empty.
    course_conditions.append(
        models.IsEmptyCondition(is_empty=models.PayloadField(key="course_id"))
    )

    return models.Filter(
        must=[
            models.FieldCondition(
                key="visibility",
                match=models.MatchAny(any=principal.allowed_visibilities),
            ),
        ],
        should=course_conditions,
    )

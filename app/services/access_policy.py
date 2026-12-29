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
        raise PermissionError(
            "User has no authorized document visibility."
        )

    course_conditions = []

    if principal.allowed_course_ids:
        course_conditions.append(
            models.FieldCondition(
                key="course_id",
                match=models.MatchAny(
                    any=principal.allowed_course_ids
                ),
            )
        )

    # Documents available across all courses may have a missing,
    # null, or empty course_id value.
    course_conditions.append(
        models.IsEmptyCondition(
            is_empty=models.PayloadField(key="course_id")
        )
    )

    course_conditions.append(
        models.FieldCondition(
            key="course_id",
            match=models.MatchValue(value=""),
        )
    )

    return models.Filter(
        must=[
            models.FieldCondition(
                key="is_active",
                match=models.MatchValue(value=True),
            ),
            models.FieldCondition(
                key="visibility",
                match=models.MatchAny(
                    any=principal.allowed_visibilities
                ),
            ),
        ],
        should=course_conditions,
    )
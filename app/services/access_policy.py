from qdrant_client import models

from app.schemas.retrieval import AuthenticatedPrincipal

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

    # Keep your existing active-document and visibility conditions.

    # When course_id is specified, use only that course
    # plus globally available documents.
    course_ids = [course_id] if course_id is not None else principal.allowed_course_ids

    course_conditions = []

    if course_ids:
        course_conditions.append(
            models.FieldCondition(
                key="course_id",
                match=models.MatchAny(any=course_ids),
            )
        )

    # Keep the existing global-document conditions here.

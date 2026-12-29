from qdrant_client import models
import pytest

from app.schemas.retrieval import AuthenticatedPrincipal
from app.services.access_policy import build_access_filter


def test_access_filter_requires_active_documents():
    principal = AuthenticatedPrincipal(
        subject="learner-1",
        role="LEARNER",
        allowed_course_ids=["course-1"],
        allowed_visibilities=["course"],
    )

    query_filter = build_access_filter(principal)

    assert query_filter.must is not None
    assert len(query_filter.must) == 2

    active_condition = query_filter.must[0]

    assert active_condition.key == "is_active"
    assert active_condition.match.value is True


def test_access_filter_includes_course_and_global_documents():
    principal = AuthenticatedPrincipal(
        subject="learner-1",
        role="LEARNER",
        allowed_course_ids=["course-1", "course-2"],
        allowed_visibilities=["course"],
    )

    query_filter = build_access_filter(principal)

    assert query_filter.should is not None
    assert len(query_filter.should) == 3


def test_access_filter_rejects_missing_visibility():
    principal = AuthenticatedPrincipal(
        subject="learner-1",
        role="LEARNER",
        allowed_course_ids=["course-1"],
        allowed_visibilities=[],
    )

    with pytest.raises(PermissionError):
        build_access_filter(principal)
"""Python enums shared by models and Pydantic schemas."""

import enum


class FeedbackCategory(enum.StrEnum):
    """Category of a feedback item."""

    bug = "bug"
    feature_request = "feature_request"
    improvement = "improvement"
    praise = "praise"
    other = "other"


class FeedbackStatus(enum.StrEnum):
    """Triage status of a feedback item."""

    new = "new"
    under_review = "under_review"
    planned = "planned"
    in_progress = "in_progress"
    done = "done"
    closed = "closed"


class FeedbackSource(enum.StrEnum):
    """How a feedback item was created."""

    form = "form"
    manual = "manual"

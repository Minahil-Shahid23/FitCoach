"""Shapes shared by many endpoints: pagination and the documented error body."""

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict


class ORMModel(BaseModel):
    """Base for response models that are filled from database objects."""

    model_config = ConfigDict(from_attributes=True)


class StrictModel(BaseModel):
    """Base for request bodies: unknown fields are an error, so typos are not silently ignored."""

    model_config = ConfigDict(extra="forbid")


T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    """The one paginated response shape (spec section 5)."""

    items: list[T]
    page: int
    page_size: int
    total: int


class PageParams(BaseModel):
    """Validated page and page_size query parameters."""

    page: int = 1
    page_size: int = 20

    @property
    def offset(self) -> int:
        """Rows to skip for this page."""
        return (self.page - 1) * self.page_size


class ErrorInfo(BaseModel):
    """Inner error object."""

    code: str
    message: str
    details: Any | None = None


class ErrorBody(BaseModel):
    """Every error response looks like this."""

    error: ErrorInfo


class Message(BaseModel):
    """A short confirmation for actions that have nothing else to return."""

    message: str

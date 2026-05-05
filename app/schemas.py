from pydantic import BaseModel


class PasteInput(BaseModel):
    raw_text: str


class CleanResult(BaseModel):
    total_extracted: int
    duplicates_removed: int
    urls: list[str]


class LinkInfo(BaseModel):
    id: int
    url: str
    is_active: bool
    last_checked: str | None
    last_status_code: int | None
    last_check_message: str | None
    created_at: str


class HealthCheckResult(BaseModel):
    total: int
    active: int
    inactive: int

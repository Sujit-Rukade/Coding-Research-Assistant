from pydantic import BaseModel, Field


class SearchResult(BaseModel):
    title: str = ""
    url: str
    snippet: str = ""


class SearchResponse(BaseModel):
    provider: str
    results: list[SearchResult] = Field(default_factory=list)
    error: str | None = None


class ScrapedPage(BaseModel):
    provider: str
    url: str
    markdown: str = ""
    error: str | None = None

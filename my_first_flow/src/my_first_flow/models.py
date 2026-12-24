"""Structured outputs passed between the agents and the flow."""

from pydantic import BaseModel, Field


class Finding(BaseModel):
    claim: str = Field(description="One factual statement supported by the quote")
    quote: str = Field(description="Exact text copied from the search result")
    source_url: str = Field(description="URL of that search result")
    source_title: str = Field(default="", description="Title of that search result")


class ResearchFindings(BaseModel):
    findings: list[Finding] = Field(default_factory=list)
    gaps: list[str] = Field(
        default_factory=list, description="Questions the sources did not answer"
    )


class CitedText(BaseModel):
    text: str = Field(description="Plain prose, without URLs or citation markers")
    source_urls: list[str] = Field(
        default_factory=list, description="URLs of the findings that support the text"
    )


class Section(BaseModel):
    heading: str
    paragraphs: list[CitedText] = Field(default_factory=list)


class BriefDraft(BaseModel):
    title: str
    key_points: list[CitedText] = Field(default_factory=list)
    sections: list[Section] = Field(default_factory=list)
    limitations: list[str] = Field(
        default_factory=list, description="What the evidence does not settle"
    )


class PublishReceipt(BaseModel):
    page_id: str = Field(description="ID returned by the create-page action")
    page_url: str = Field(default="", description="URL returned by that action")

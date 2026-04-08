from typing import List

from pydantic import BaseModel, Field, field_validator


class QuickPromptItem(BaseModel):
    id: int | None = None
    text: str = Field(..., min_length=1, max_length=255)
    position: int


class QuickPromptUpdateRequest(BaseModel):
    prompts: List[str] = Field(..., min_length=3, max_length=3)

    @field_validator("prompts")
    @classmethod
    def validate_prompts(cls, v: List[str]) -> List[str]:
        for p in v:
            if not p.strip():
                raise ValueError("Prompts cannot be empty strings")
        return v


class QuickPromptResponse(BaseModel):
    prompts: List[str]

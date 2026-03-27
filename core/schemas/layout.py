from typing import Any, Optional

from pydantic import BaseModel, ConfigDict


class FieldBase(BaseModel):
    key: str
    value: str
    type: str = "text"


class FieldCreate(FieldBase):
    pass


class FieldResponse(FieldBase):
    id: str
    model_config = ConfigDict(from_attributes=True)


class ItemBase(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None


class ItemCreate(ItemBase):
    fields: list[FieldCreate] = []


class ItemResponse(ItemBase):
    id: str
    fields: list[FieldResponse] = []
    model_config = ConfigDict(from_attributes=True)


class LayoutBase(BaseModel):
    type: str  # e.g., 'grid', 'flex', 'text-only'
    cssClasses: str = ""


class LayoutCreate(LayoutBase):
    pass


class LayoutResponse(LayoutBase):
    id: str
    model_config = ConfigDict(from_attributes=True)


class ComponentBase(BaseModel):
    name: str
    sortOrder: int = 0
    cssClasses: str = ""


class ComponentCreate(ComponentBase):
    items: list[ItemCreate] = []


class ComponentResponse(ComponentBase):
    id: str
    items: list[ItemResponse] = []
    model_config = ConfigDict(from_attributes=True)


class SectionBase(BaseModel):
    name: str
    sortOrder: int = 0
    isActive: bool = True


class SectionCreate(SectionBase):
    layout: LayoutCreate
    components: list[ComponentCreate] = []


class SectionResponse(SectionBase):
    id: str
    layout: LayoutResponse
    components: list[ComponentResponse] = []
    model_config = ConfigDict(from_attributes=True)


class PageBase(BaseModel):
    slug: str
    title: str
    metadata: dict[str, Any] = {}


class PageCreate(PageBase):
    sections: list[SectionCreate] = []


class PageResponse(PageBase):
    id: str
    sections: list[SectionResponse] = []
    model_config = ConfigDict(from_attributes=True)


class PageUpdate(BaseModel):
    title: Optional[str] = None
    metadata: Optional[dict[str, Any]] = None

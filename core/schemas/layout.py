from datetime import datetime
from enum import Enum
from typing import Annotated, Any, List, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field


class FieldConfig(str, Enum):
    MANDATORY = "MANDATORY"
    OPTIONAL = "OPTIONAL"
    NONE = "NONE"


# --- Layout Models (Polymorphic) ---


class BaseLayout(BaseModel):
    """Base class for all layout types."""

    model_config = ConfigDict(populate_by_name=True)

    type: str
    css_classes: Optional[str] = Field(default=None, alias="cssClasses")


class GridLayout(BaseLayout):
    type: Literal["GRID"] = "GRID"
    rowLength: int = Field(..., gt=0, description="Number of items per row")
    showPagination: bool = Field(default=False, alias="showPagination")


class MasonryLayout(BaseLayout):
    type: Literal["MASONRY"] = "MASONRY"
    rowLength: int = Field(..., gt=0, description="Target column count")
    gap: int = 16


class ListLayout(BaseLayout):
    type: Literal["LIST"] = "LIST"
    showDivider: bool = Field(default=True, alias="showDivider")


class CarouselLayout(BaseLayout):
    type: Literal["CAROUSEL"] = "CAROUSEL"
    autoplay: bool = True
    interval: int = 5000


class AccordionLayout(BaseLayout):
    type: Literal["ACCORDION"] = "ACCORDION"
    allowMultiple: bool = Field(default=False, alias="allowMultiple")
    defaultExpanded: bool = Field(default=False, alias="defaultExpanded")


# Polymorphic Union for Layouts
LayoutType = Annotated[
    Union[
        GridLayout,
        MasonryLayout,
        ListLayout,
        CarouselLayout,
        AccordionLayout,
    ],
    Field(discriminator="type"),
]


# --- Section Models (Polymorphic) ---


class SectionBase(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: Optional[str] = None
    title: str = Field(..., alias="name")  # Mapping name (DB) to title (Test/Frontend)
    description: Optional[str] = None
    type: str
    layout: LayoutType

    # Fundamental Section Fields
    sort_order: int = Field(default=0, alias="sortOrder")
    is_active: bool = Field(default=True, alias="isActive")
    components: List[dict] = []  # For legacy/component consistency


class MultiItemSection(SectionBase):
    type: Literal["MULTI_ITEM"] = "MULTI_ITEM"
    picture: FieldConfig = FieldConfig.NONE
    link: FieldConfig = FieldConfig.NONE
    category: FieldConfig = FieldConfig.NONE
    desc: FieldConfig = FieldConfig.NONE
    date: FieldConfig = FieldConfig.NONE
    event_range: FieldConfig = Field(default=FieldConfig.NONE, alias="eventRange")
    location: FieldConfig = FieldConfig.NONE
    subtitle: FieldConfig = FieldConfig.NONE
    action_button_prim: FieldConfig = Field(
        default=FieldConfig.NONE, alias="actionButtonPrim"
    )
    action_button_scd: FieldConfig = Field(
        default=FieldConfig.NONE, alias="actionButtonScd"
    )
    list_items: FieldConfig = Field(default=FieldConfig.NONE, alias="listItems")

    # Dynamic items/nodes
    items: List[Any] = []
    show_more_url: Optional[str] = Field(None, alias="showMoreUrl")


class BannerSection(SectionBase):
    type: Literal["BANNER"] = "BANNER"
    # Mandatory field for Banner [AC -]
    picture: str = Field(..., min_length=1, description="Banner image URL is mandatory")
    target_url: Optional[str] = Field(default=None, alias="targetUrl")


class ArticleSection(SectionBase):
    type: Literal["ARTICLE"] = "ARTICLE"
    # Mandatory field for Article [AC -]
    body: str = Field(..., min_length=1, description="Article body is mandatory")
    picture: Optional[str] = None
    author: Optional[str] = None
    published_at: Optional[datetime] = Field(default=None, alias="publishedAt")


# Polymorphic Union for Sections
SectionType = Annotated[
    Union[
        MultiItemSection,
        BannerSection,
        ArticleSection,
    ],
    Field(discriminator="type"),
]


# Root response models
class PageCreate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    slug: str
    title: str
    metadata: dict = {}
    sections: List[SectionType]


class PageResponse(PageCreate):
    id: Optional[str] = None


class ItemBase(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: str = Field(..., min_length=1)
    sort_order: int = Field(default=0, alias="sortOrder")
    attribute: dict[str, Any] = Field(default_factory=dict)
    section_id: int = Field(..., alias="sectionId")


class ItemCreate(ItemBase):
    pass


class ItemResponse(ItemBase):
    id: int


# Backward Compatibility Aliases
SectionCreate = SectionType
SectionResponse = SectionType
LayoutCreate = LayoutType
LayoutResponse = LayoutType
ComponentCreate = dict
ComponentResponse = dict
ItemCreateSchema = ItemCreate
ItemResponseSchema = ItemResponse

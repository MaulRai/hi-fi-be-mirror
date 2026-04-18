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
    variant: Optional[str] = None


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
    subtitle: Optional[str] = None
    type: str

    # Fundamental Section Fields
    sort_order: int = Field(default=0, alias="sortOrder")
    is_active: bool = Field(default=True, alias="isActive")


class MultiItemSection(SectionBase):
    type: Literal["MULTI_ITEM"] = "MULTI_ITEM"
    layout: LayoutType
    picture: FieldConfig = FieldConfig.NONE
    link: FieldConfig = FieldConfig.NONE
    category: FieldConfig = FieldConfig.NONE
    desc: FieldConfig = FieldConfig.NONE
    date: FieldConfig = FieldConfig.NONE
    event_range: FieldConfig = Field(default=FieldConfig.NONE, alias="eventRange")
    location: FieldConfig = FieldConfig.NONE
    item_subtitle: FieldConfig = Field(default=FieldConfig.NONE, alias="itemSubtitle")
    action_button_prim: FieldConfig = Field(
        default=FieldConfig.NONE, alias="actionButtonPrim"
    )
    action_button_scd: FieldConfig = Field(
        default=FieldConfig.NONE, alias="actionButtonScd"
    )
    bullet_points: FieldConfig = Field(default=FieldConfig.NONE, alias="listItems")

    # Dynamic items/nodes
    items: List[Any] = []
    show_more_url: Optional[str] = Field(None, alias="showMoreUrl")


class BannerSection(SectionBase):
    type: Literal["BANNER"] = "BANNER"
    # Mandatory field for Banner [AC -]
    picture: str = Field(..., min_length=1, description="Banner image URL is mandatory")
    target_url: Optional[str] = Field(default=None, alias="targetUrl")
    category: Optional[str] = None


class ArticleSection(SectionBase):
    type: Literal["ARTICLE"] = "ARTICLE"
    # Mandatory field for Article [AC -]
    body: str = Field(..., min_length=1, description="Article body is mandatory")
    picture: Optional[str] = None
    published_at: Optional[datetime] = Field(default=None, alias="publishedAt")


class SnippetButton(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    href: str
    icon: Optional[str] = None
    bg_color: Optional[str] = Field(None, alias="bgColor")


class SnippetSection(SectionBase):
    type: Literal["SNIPPET"] = "SNIPPET"
    desc: str = Field(..., min_length=1, description="Description is required")
    buttons: dict[str, SnippetButton] = Field(default_factory=dict)


# Polymorphic Union for Sections
SectionType = Annotated[
    Union[
        MultiItemSection,
        BannerSection,
        ArticleSection,
        SnippetSection,
    ],
    Field(discriminator="type"),
]


# Root response models
class PageCreate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)
    slug: str
    title: str


class PageResponse(PageCreate):
    id: Optional[str] = None
    sections: List[SectionType] = []


class ItemBase(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: str = Field(..., min_length=1)
    sort_order: int = Field(default=0, alias="sortOrder")
    attribute: dict[str, Any] = Field(default_factory=dict)


class ItemCreate(ItemBase):
    pass


class ItemResponse(ItemBase):
    id: int
    section_id: int = Field(..., alias="sectionId")


# Backward Compatibility Aliases
SectionCreate = SectionType
SectionResponse = SectionType
LayoutCreate = LayoutType
LayoutResponse = LayoutType
ComponentCreate = dict
ComponentResponse = dict
ItemCreateSchema = ItemCreate
ItemResponseSchema = ItemResponse

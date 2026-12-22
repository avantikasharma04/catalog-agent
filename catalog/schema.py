from enum import Enum
from pydantic import BaseModel, Field


class Department(str, Enum):
    women = "women"
    men = "men"


class SizeSystem(str, Enum):
    letter = "letter"
    EU = "EU"
    UK = "UK"
    IT = "IT"
    US = "US"
    waist = "waist"


class FiberShare(BaseModel):
    fiber: str
    percent: float = Field(ge=0, le=100)


class Product(BaseModel):
    supplier_id: str
    supplier_sku: str
    title: str
    department: Department
    category: str
    subcategory: str
    supplier_color: str
    color_name: str
    color_family: str
    size_system: SizeSystem
    sizes: list[str]
    us_sizes: list[str]
    fibers: list[FiberShare]
    wholesale_price: float = Field(gt=0)
    currency: str
    retail_price_usd: float = Field(gt=0)
    country_of_origin: str | None = None
    care: str | None = None

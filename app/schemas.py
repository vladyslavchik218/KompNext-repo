from pydantic import BaseModel, Field, ConfigDict
from decimal import Decimal
from datetime import datetime
from decimal import Decimal

#схема створення категорії

class CategoryCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    slug: str = Field(min_length=2, max_length=120)
    description: str | None = None

#схема відповіді сервера

class CategoryResponse(BaseModel):
    id: int
    name: str
    slug: str
    description: str | None = None
    model_config = ConfigDict(from_attributes=True)


# PRODUCT CREATE



class ProductCreate(BaseModel):
    category_id: int = Field(gt=0)

    name: str = Field(min_length=2, max_length=200)
    brand: str = Field(min_length=1, max_length=100)

    sku: str | None = Field(default=None, max_length=64)
    description: str | None = None

    price: Decimal = Field(
        gt=0,
        max_digits=12,
        decimal_places=2
    )

    stock_quantity: int = Field(default=0, ge=0)
    image_url: str | None = None
    is_active: bool = True


# PRODUCT UPDATE


class ProductUpdate(BaseModel):
    category_id: int | None = Field(default=None, gt=0)

    name: str | None = Field(
        default=None,
        min_length=2,
        max_length=200
    )

    brand: str | None = Field(default=None, max_length=100)
    sku: str | None = None
    description: str | None = None

    price: Decimal | None = Field(
        default=None,
        gt=0,
        max_digits=12,
        decimal_places=2
    )

    stock_quantity: int | None = Field(default=None, ge=0)
    image_url: str | None = None
    is_active: bool | None = None


# PRODUCT RESPONSE


class ProductResponse(BaseModel):
    id: int
    category_id: int

    name: str
    brand: str
    sku: str | None
    description: str | None

    price: Decimal
    stock_quantity: int

    image_url: str | None
    is_active: bool

    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )


# BUILD CREATE


class BuildCreate(BaseModel):

    name: str = Field(
        min_length=2,
        max_length=200
    )

    slug: str = Field(
        min_length=2,
        max_length=200
    )

    description: str | None = None

    is_active: bool = True


# BUILD RESPONSE


class BuildResponse(BaseModel):

    id: int
    name: str
    slug: str
    description: str | None
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(
        from_attributes=True
    )

#BUILD DETAIL RESPONSE

class BuildDetailResponse(BuildResponse):

    total_price: Decimal




# BUILD COMPONENT CREATE


class BuildComponentCreate(BaseModel):

    product_id: int = Field(gt=0)

    component_type: str = Field(
        min_length=2,
        max_length=50
    )

    quantity: int = Field(
        default=1,
        ge=1
    )

    is_default: bool = True



# BUILD COMPONENT RESPONSE


class BuildComponentResponse(BaseModel):

    id: int
    build_id: int
    product_id: int

    component_type: str
    quantity: int
    is_default: bool

    model_config = ConfigDict(
        from_attributes=True
    )

# ORDER ITEM CREATE

class OrderItemCreate(BaseModel):

    product_id: int = Field(gt=0)

    quantity: int = Field(
        default=1,
        ge=1
    )


# ORDER CREATE

class OrderCreate(BaseModel):

    customer_name: str = Field(
        min_length=2,
        max_length=150
    )

    phone: str = Field(
        min_length=5,
        max_length=30
    )

    email: str = Field(
        min_length=5,
        max_length=150
    )

    city: str = Field(
        min_length=2,
        max_length=100
    )

    items: list[OrderItemCreate] = Field(
        min_length=1
    )


# ORDER ITEM RESPONSE

class OrderItemResponse(BaseModel):

    id: int
    order_id: int
    product_id: int
    product_name: str
    price: Decimal
    quantity: int

    model_config = ConfigDict(
        from_attributes=True
    )


# ORDER RESPONSE

class OrderResponse(BaseModel):

    id: int
    customer_name: str
    phone: str
    email: str
    city: str
    total_price: Decimal
    status: str
    created_at: datetime
    items: list[OrderItemResponse]

    model_config = ConfigDict(
        from_attributes=True
    )

class OrderStatusUpdate(BaseModel):
    status: str = Field(
        pattern="^(new|processing|completed|cancelled)$"
    )

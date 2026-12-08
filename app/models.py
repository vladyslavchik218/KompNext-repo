
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base



# 1.КАТЕГОРІЇ ТОВАРІВ


class Category(Base):

    __tablename__ = "categories"

    # Унікальний ідентифікатор категорії
    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    # Назва категорії
    name: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False
    )

    # URL-адреса категорії
    slug: Mapped[str] = mapped_column(
        String(120),
        unique=True,
        nullable=False
    )

    # Опис категорії
    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    # Зв'язок із товарами
    products: Mapped[list["Product"]] = relationship(
        back_populates="category"
    )



# 2. ТОВАРИ


class Product(Base):

    __tablename__ = "products"

    # Унікальний ідентифікатор товару
    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    # Категорія, до якої належить товар
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    # Назва товару
    name: Mapped[str] = mapped_column(
        String(200),
        nullable=False
    )

    # Виробник
    brand: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    # Артикул товару
    sku: Mapped[str | None] = mapped_column(
        String(64),
        unique=True,
        nullable=True
    )

    # Опис товару
    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    # Ціна товару
    price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False
    )

    # Кількість товару на складі
    stock_quantity: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default=text("0"),
        nullable=False
    )

    # Посилання на фотографію
    image_url: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True
    )

    # Чи доступний товар у магазині
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=text("true"),
        nullable=False
    )

    # Дата створення товару
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    # Перевірки правильності значень
    __table_args__ = (
        CheckConstraint(
            "price >= 0",
            name="ck_products_price_nonnegative"
        ),

        CheckConstraint(
            "stock_quantity >= 0",
            name="ck_products_stock_nonnegative"
        ),
    )

    # Зв'язок із категорією
    category: Mapped["Category"] = relationship(
        back_populates="products"
    )

    # Зв'язок зі збірками ПК
    build_components: Mapped[list["BuildComponent"]] = relationship(
        back_populates="product"
    )



# 3. ГОТОВІ ЗБІРКИ ПК


class Build(Base):

    __tablename__ = "builds"

    # Унікальний ідентифікатор збірки
    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    # Назва збірки
    name: Mapped[str] = mapped_column(
        String(200),
        nullable=False
    )

    # URL-адреса збірки
    slug: Mapped[str] = mapped_column(
        String(200),
        unique=True,
        nullable=False
    )

    # Опис збірки
    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    # Чи відображається збірка в магазині
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=text("true"),
        nullable=False
    )

    # Дата створення збірки
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    # Комплектуючі, які входять у збірку
    components: Mapped[list["BuildComponent"]] = relationship(
        back_populates="build",
        cascade="all, delete-orphan"
    )


#комплектуючі пк

class BuildComponent(Base):

    __tablename__ = "build_components"

    # Унікальний ідентифікатор запису
    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    # До якої збірки належить комплектуюча
    build_id: Mapped[int] = mapped_column(
        ForeignKey("builds.id", ondelete="CASCADE"),
        nullable=False
    )

    # Який саме товар використовується
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"),
        nullable=False
    )

    # Тип комплектуючої: CPU, GPU, RAM тощо
    component_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )

    # Кількість однакових комплектуючих
    quantity: Mapped[int] = mapped_column(
        Integer,
        default=1,
        server_default=text("1"),
        nullable=False
    )

    # Чи є ця комплектуюча стандартною
    is_default: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=text("true"),
        nullable=False
    )

    # Обмеження та індекси
    __table_args__ = (

        # Один і той самий товар не додається двічі
        # до однієї збірки
        UniqueConstraint(
            "build_id",
            "product_id",
            name="uq_build_product"
        ),

        # Кількість комплектуючих повинна бути більшою за 0
        CheckConstraint(
            "quantity > 0",
            name="ck_build_component_quantity_positive"
        ),

        # Для одного типу комплектуючих
        # може бути лише один стандартний варіант
        Index(
            "uq_build_component_default_type",
            "build_id",
            "component_type",
            unique=True,
            postgresql_where=text("is_default IS TRUE")
        ),
    )

    # Зв'язок зі збіркою
    build: Mapped["Build"] = relationship(
        back_populates="components"
    )

    # Зв'язок із товаром
    product: Mapped["Product"] = relationship(
        back_populates="build_components"
    )

# 5. ЗАМОВЛЕННЯ

class Order(Base):

    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    customer_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    phone: Mapped[str] = mapped_column(
        String(30),
        nullable=False
    )

    email: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    city: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    total_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default="new",
        server_default=text("'new'"),
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order",
        cascade="all, delete-orphan"
    )

# 6. ТОВАРИ ЗАМОВЛЕННЯ

class OrderItem(Base):

    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"),
        nullable=False
    )

    product_name: Mapped[str] = mapped_column(
        String(200),
        nullable=False
    )

    price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False
    )

    quantity: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    order: Mapped["Order"] = relationship(
        back_populates="items"
    )

    product: Mapped["Product"] = relationship()

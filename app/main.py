
import json
import urllib.request
import os
import secrets
from decimal import Decimal
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.models import (
    Build,
    BuildComponent,
    Category,
    Product,
    Order,
    OrderItem,
)
from app.schemas import (
    BuildComponentCreate,
    BuildComponentResponse,
    BuildCreate,
    BuildDetailResponse,
    BuildResponse,
    CategoryCreate,
    CategoryResponse,
    ProductCreate,
    ProductResponse,
    ProductUpdate,
    OrderCreate,
    OrderResponse,
    OrderStatusUpdate,
)


BASE_DIR = Path(__file__).resolve().parent


# HTTP BASIC АВТОРИЗАЦІЯ

security = HTTPBasic()


def verify_admin(
    credentials: HTTPBasicCredentials = Depends(security)
):
    admin_username = os.getenv("KOMPNEXT_ADMIN_USER")
    admin_password = os.getenv("KOMPNEXT_ADMIN_PASSWORD")

    if not admin_username or not admin_password:
        raise HTTPException(
            status_code=500,
            detail="Admin credentials are not configured"
        )

    username_ok = secrets.compare_digest(
        credentials.username,
        admin_username
    )

    password_ok = secrets.compare_digest(
        credentials.password,
        admin_password
    )

    if not (username_ok and password_ok):
        raise HTTPException(
            status_code=401,
            detail="Неправильний логін або пароль",
            headers={"WWW-Authenticate": "Basic"}
        )

    return credentials.username


# FASTAPI

app = FastAPI(
    title="КомпNext",
    description="Інтернет-магазин комп'ютерних комплектуючих",
    version="0.1.0"
)


app.mount(
    "/static",
    StaticFiles(directory=BASE_DIR / "static"),
    name="static"
)


templates = Jinja2Templates(
    directory=BASE_DIR / "templates"
)


# TELEGRAM CRM

def send_telegram_notification(order: Order):
    bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")

    if not bot_token or not chat_id:
        print("Telegram не налаштований. Сповіщення пропущено.")
        return

    items_text = ""

    for item in order.items:
        item_total = item.price * item.quantity

        items_text += (
            f"\n• {item.product_name}"
            f"\n  {item.quantity} шт. × {item.price} грн"
            f" = {item_total} грн\n"
        )

    message = (
        f"🛒 НОВЕ ЗАМОВЛЕННЯ KOMP NEXT\n\n"
        f"🆔 Замовлення: #{order.id}\n"
        f"👤 Клієнт: {order.customer_name}\n"
        f"📞 Телефон: {order.phone}\n"
        f"📧 Email: {order.email}\n"
        f"📍 Місто: {order.city}\n\n"
        f"📦 Товари:\n{items_text}\n"
        f"💰 Разом: {order.total_price} грн\n"
        f"📌 Статус: {order.status}"
    )

    payload = {
        "chat_id": chat_id,
        "text": message
    }

    telegram_request = urllib.request.Request(
        url=f"https://api.telegram.org/bot{bot_token}/sendMessage",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urllib.request.urlopen(
            telegram_request,
            timeout=5
        ) as response:
            result = json.loads(
                response.read().decode("utf-8")
            )

            if result.get("ok"):
                print(
                    f"Telegram: сповіщення про замовлення #{order.id} надіслано"
                )
            else:
                print("Telegram не підтвердив відправлення")

    except Exception as error:
        print(f"Помилка Telegram: {error}")


# ГОЛОВНА СТОРІНКА

@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "page_title": "Готовий оновити свій ПК?"
        }
    )


# КАТАЛОГ

@app.get("/catalog", response_class=HTMLResponse)
def catalog(
    request: Request,
    db: Session = Depends(get_db)
):
    query = (
        select(Product)
        .where(Product.is_active.is_(True))
        .order_by(Product.id)
    )

    products = db.scalars(query).all()

    return templates.TemplateResponse(
        request=request,
        name="catalog.html",
        context={
            "page_title": "Каталог",
            "products": products
        }
    )


# КОШИК

@app.get("/cart", response_class=HTMLResponse)
def cart(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="cart.html",
        context={
            "page_title": "Кошик"
        }
    )


# ОФОРМЛЕННЯ ЗАМОВЛЕННЯ

@app.get("/checkout", response_class=HTMLResponse)
def checkout(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="checkout.html",
        context={
            "page_title": "Оформлення замовлення"
        }
    )


# ПРО НАС

@app.get("/about", response_class=HTMLResponse)
def about(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="placeholder.html",
        context={
            "page_title": "Про нас",
            "heading": "Про КомпNext",
            "description": "Ми допомагаємо зібрати ПК твоєї мрії."
        }
    )


# ПЕРЕВІРКА API

@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "message": "КомпNext працює!"
    }


@app.get("/api/health/db")
def database_health():
    try:
        with engine.connect() as connection:
            result = connection.execute(text("SELECT 1"))
            value = result.scalar_one()

        return {
            "status": "ok",
            "database": "connected",
            "text_query": value
        }

    except SQLAlchemyError as e:
        raise HTTPException(
            status_code=500,
            detail=f"Database connection error: {str(e)}"
        )


# КАТЕГОРІЇ

@app.post(
    "/api/categories",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED
)
def create_category(
    category_data: CategoryCreate,
    db: Session = Depends(get_db)
):
    new_category = Category(
        name=category_data.name,
        slug=category_data.slug,
        description=category_data.description
    )

    db.add(new_category)

    try:
        db.commit()
        db.refresh(new_category)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Категорія з такою назвою або slug вже існує"
        )

    return new_category


@app.get(
    "/api/categories",
    response_model=list[CategoryResponse]
)
def get_categories(
    db: Session = Depends(get_db)
):
    query = select(Category).order_by(Category.id)
    categories = db.scalars(query).all()

    return categories


# ТОВАРИ

@app.post(
    "/api/products",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED
)
def create_product(
    product_data: ProductCreate,
    db: Session = Depends(get_db)
):
    category = db.get(Category, product_data.category_id)

    if category is None:
        raise HTTPException(
            status_code=404,
            detail="Категорію не знайдено"
        )

    new_product = Product(
        **product_data.model_dump()
    )

    db.add(new_product)

    try:
        db.commit()
        db.refresh(new_product)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="SKU вже використовується або порушено обмеження бази даних"
        )

    return new_product


@app.get(
    "/api/products",
    response_model=list[ProductResponse]
)
def get_products(
    active_only: bool = True,
    db: Session = Depends(get_db)
):
    query = select(Product)

    if active_only:
        query = query.where(Product.is_active.is_(True))

    query = query.order_by(Product.id)

    products = db.scalars(query).all()

    return products


@app.get(
    "/api/products/{product_id}",
    response_model=ProductResponse
)
def get_product(
    product_id: int,
    db: Session = Depends(get_db)
):
    product = db.get(Product, product_id)

    if product is None:
        raise HTTPException(
            status_code=404,
            detail="Товар не знайдено"
        )

    return product


@app.patch(
    "/api/products/{product_id}",
    response_model=ProductResponse
)
def update_product(
    product_id: int,
    product_data: ProductUpdate,
    db: Session = Depends(get_db)
):
    product = db.get(Product, product_id)

    if product is None:
        raise HTTPException(
            status_code=404,
            detail="Товар не знайдено"
        )

    update_data = product_data.model_dump(
        exclude_unset=True
    )

    if not update_data:
        raise HTTPException(
            status_code=422,
            detail="Не передано жодного поля для оновлення"
        )

    required_fields = {
        "category_id",
        "name",
        "brand",
        "price",
        "stock_quantity",
        "is_active"
    }

    for field in required_fields:
        if field in update_data and update_data[field] is None:
            raise HTTPException(
                status_code=422,
                detail=f"Поле {field} не може бути порожнім"
            )

    if "category_id" in update_data:
        category = db.get(
            Category,
            update_data["category_id"]
        )

        if category is None:
            raise HTTPException(
                status_code=404,
                detail="Нову категорію не знайдено"
            )

    for field, value in update_data.items():
        setattr(product, field, value)

    try:
        db.commit()
        db.refresh(product)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Не вдалося оновити товар: перевір SKU та обмеження бази"
        )

    return product


@app.delete(
    "/api/products/{product_id}",
    response_model=ProductResponse
)
def deactivate_product(
    product_id: int,
    db: Session = Depends(get_db)
):
    product = db.get(Product, product_id)

    if product is None:
        raise HTTPException(
            status_code=404,
            detail="Товар не знайдено"
        )

    product.is_active = False

    db.commit()
    db.refresh(product)

    return product


# ЗБІРКИ ПК

@app.post(
    "/api/builds",
    response_model=BuildResponse,
    status_code=status.HTTP_201_CREATED
)
def create_build(
    build_data: BuildCreate,
    db: Session = Depends(get_db)
):
    new_build = Build(
        **build_data.model_dump()
    )

    db.add(new_build)

    try:
        db.commit()
        db.refresh(new_build)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Збірка з таким URL вже існує"
        )

    return new_build


@app.get(
    "/api/builds",
    response_model=list[BuildResponse]
)
def get_builds(
    db: Session = Depends(get_db)
):
    query = select(Build).order_by(Build.id)

    builds = db.scalars(query).all()

    return builds


@app.get(
    "/api/builds/{build_id}",
    response_model=BuildDetailResponse
)
def get_build(
    build_id: int,
    db: Session = Depends(get_db)
):
    build = db.get(Build, build_id)

    if build is None:
        raise HTTPException(
            status_code=404,
            detail="Збірку не знайдено"
        )

    total_price = sum(
        (
            component.product.price * component.quantity
            for component in build.components
            if component.is_default
        ),
        Decimal("0.00")
    )

    return {
        "id": build.id,
        "name": build.name,
        "slug": build.slug,
        "description": build.description,
        "is_active": build.is_active,
        "created_at": build.created_at,
        "total_price": total_price,
    }


@app.post(
    "/api/builds/{build_id}/components",
    response_model=BuildComponentResponse,
    status_code=status.HTTP_201_CREATED
)
def add_build_component(
    build_id: int,
    component_data: BuildComponentCreate,
    db: Session = Depends(get_db)
):
    build = db.get(Build, build_id)

    if build is None:
        raise HTTPException(
            status_code=404,
            detail="Збірку не знайдено"
        )

    product = db.get(Product, component_data.product_id)

    if product is None:
        raise HTTPException(
            status_code=404,
            detail="Товар не знайдено"
        )

    if not product.is_active:
        raise HTTPException(
            status_code=400,
            detail="Цей товар неактивний"
        )

    existing_default = db.scalar(
        select(BuildComponent).where(
            BuildComponent.build_id == build_id,
            BuildComponent.component_type == component_data.component_type,
            BuildComponent.is_default.is_(True)
        )
    )

    if component_data.is_default and existing_default is not None:
        raise HTTPException(
            status_code=409,
            detail="Для цього типу комплектуючих вже є стандартний варіант"
        )

    if not component_data.is_default and existing_default is None:
        raise HTTPException(
            status_code=409,
            detail="Спочатку потрібно додати стандартну комплектуючу"
        )

    new_component = BuildComponent(
        build_id=build_id,
        **component_data.model_dump()
    )

    db.add(new_component)

    try:
        db.commit()
        db.refresh(new_component)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Ця комплектуюча вже додана до збірки"
        )

    return new_component


@app.get(
    "/api/builds/{build_id}/components",
    response_model=list[BuildComponentResponse]
)
def get_build_components(
    build_id: int,
    db: Session = Depends(get_db)
):
    build = db.get(Build, build_id)

    if build is None:
        raise HTTPException(
            status_code=404,
            detail="Збірку не знайдено"
        )

    query = (
        select(BuildComponent)
        .where(BuildComponent.build_id == build_id)
        .order_by(BuildComponent.id)
    )

    components = db.scalars(query).all()

    return components


# ЗАМОВЛЕННЯ

@app.post(
    "/api/orders",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED
)
def create_order(
    order_data: OrderCreate,
    db: Session = Depends(get_db)
):
    order = Order(
        customer_name=order_data.customer_name,
        phone=order_data.phone,
        email=order_data.email,
        city=order_data.city,
        total_price=Decimal("0.00")
    )

    for item in order_data.items:
        product = db.get(Product, item.product_id)

        if product is None or not product.is_active:
            raise HTTPException(
                status_code=404,
                detail=f"Товар ID {item.product_id} не знайдено"
            )

        order.total_price += product.price * item.quantity

        order.items.append(
            OrderItem(
                product_id=product.id,
                product_name=product.name,
                price=product.price,
                quantity=item.quantity
            )
        )

    db.add(order)

    try:
        db.commit()
        db.refresh(order)

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Помилка збереження замовлення"
        )

    # Надсилаємо повідомлення в Telegram після збереження замовлення
    send_telegram_notification(order)

    return order


# АДМІНКА: ПЕРЕГЛЯД УСІХ ЗАМОВЛЕНЬ

@app.get(
    "/api/orders",
    response_model=list[OrderResponse]
)
def get_orders(
    db: Session = Depends(get_db),
    _: str = Depends(verify_admin)
):
    query = (
        select(Order)
        .order_by(Order.created_at.desc())
    )

    return db.scalars(query).all()


# АДМІНКА: HTML-СТОРІНКА ЗАМОВЛЕНЬ

@app.get(
    "/orders",
    response_class=HTMLResponse
)
def orders_page(
    request: Request,
    _: str = Depends(verify_admin)
):
    return templates.TemplateResponse(
        request=request,
        name="orders.html",
        context={}
    )


# АДМІНКА: ЗМІНА СТАТУСУ ЗАМОВЛЕННЯ

@app.patch(
    "/api/orders/{order_id}",
    response_model=OrderResponse
)
def update_order_status(
    order_id: int,
    status_data: OrderStatusUpdate,
    db: Session = Depends(get_db),
    _: str = Depends(verify_admin)
):
    order = db.get(Order, order_id)

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="Замовлення не знайдено"
        )

    order.status = status_data.status

    try:
        db.commit()
        db.refresh(order)

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Помилка оновлення замовлення"
        )

    return order

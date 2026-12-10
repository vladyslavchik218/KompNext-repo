import json
import os
import secrets
import urllib.request
from decimal import Decimal
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.models import Build, BuildComponent, Category, Order, OrderItem, Product
from app.schemas import (
    BuildComponentCreate,
    BuildComponentResponse,
    BuildCreate,
    BuildDetailResponse,
    BuildResponse,
    CategoryCreate,
    CategoryResponse,
    OrderCreate,
    OrderResponse,
    OrderStatusUpdate,
    ProductCreate,
    ProductResponse,
    ProductUpdate,
)

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(
    title="КомпNext",
    description="Інтернет-магазин комп'ютерних комплектуючих",
    version="0.1.0",
)

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")
security = HTTPBasic()


# ---------- ДОПОМІЖНЕ ----------

def page(request: Request, name: str, **context):
    return templates.TemplateResponse(request=request, name=name, context=context)


def verify_admin(
    credentials: HTTPBasicCredentials = Depends(security),
):
    admin_user = os.getenv("KOMPNEXT_ADMIN_USER")
    admin_password = os.getenv("KOMPNEXT_ADMIN_PASSWORD")

    if not admin_user or not admin_password:
        raise HTTPException(status_code=500, detail="Admin credentials are not configured")

    if not (
        secrets.compare_digest(credentials.username, admin_user)
        and secrets.compare_digest(credentials.password, admin_password)
    ):
        raise HTTPException(
            status_code=401,
            detail="Неправильний логін або пароль",
            headers={"WWW-Authenticate": "Basic"},
        )

    return credentials.username


def send_telegram_notification(order: Order):
    bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")

    if not bot_token or not chat_id:
        print("Telegram не налаштований. Сповіщення пропущено.")
        return

    items_text = "".join(
        f"\n• {item.product_name}\n  {item.quantity} шт. × {item.price} грн"
        f" = {item.price * item.quantity} грн\n"
        for item in order.items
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

    request = urllib.request.Request(
        url=f"https://api.telegram.org/bot{bot_token}/sendMessage",
        data=json.dumps({"chat_id": chat_id, "text": message}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            result = json.loads(response.read().decode("utf-8"))
            if result.get("ok"):
                print(f"Telegram: сповіщення про замовлення #{order.id} надіслано")
            else:
                print("Telegram не підтвердив відправлення")
    except Exception as error:
        print(f"Помилка Telegram: {error}")


# ---------- HTML-СТОРІНКИ ----------

@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return page(request, "index.html", page_title="Готовий оновити свій ПК?")


@app.get("/catalog", response_class=HTMLResponse)
def catalog(request: Request, db: Session = Depends(get_db)):
    products = db.scalars(
        select(Product)
        .where(Product.is_active.is_(True))
        .order_by(Product.id)
    ).all()
    return page(request, "catalog.html", page_title="Каталог", products=products)


@app.get("/cart", response_class=HTMLResponse)
def cart(request: Request):
    return page(request, "cart.html", page_title="Кошик")


@app.get("/checkout", response_class=HTMLResponse)
def checkout(request: Request):
    return page(request, "checkout.html", page_title="Оформлення замовлення")


@app.get("/about", response_class=HTMLResponse)
def about(request: Request):
    return page(
        request,
        "placeholder.html",
        page_title="Про нас",
        heading="Про КомпNext",
        description="Ми допомагаємо зібрати ПК твоєї мрії.",
    )


@app.get("/orders", response_class=HTMLResponse)
def orders_page(request: Request, _: str = Depends(verify_admin)):
    return page(request, "orders.html")


# ---------- HEALTHCHECK ----------

@app.get("/api/health")
def health_check():
    return {"status": "ok", "message": "КомпNext працює!"}


@app.get("/api/health/db")
def database_health():
    try:
        with engine.connect() as connection:
            value = connection.execute(text("SELECT 1")).scalar_one()
        return {"status": "ok", "database": "connected", "text_query": value}
    except SQLAlchemyError as e:
        raise HTTPException(status_code=500, detail=f"Database connection error: {e}")


# ---------- КАТЕГОРІЇ ----------

@app.post("/api/categories", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
def create_category(category_data: CategoryCreate, db: Session = Depends(get_db)):
    category = Category(**category_data.model_dump())
    db.add(category)
    try:
        db.commit()
        db.refresh(category)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Категорія з такою назвою або slug вже існує")
    return category


@app.get("/api/categories", response_model=list[CategoryResponse])
def get_categories(db: Session = Depends(get_db)):
    return db.scalars(select(Category).order_by(Category.id)).all()


# ---------- ТОВАРИ ----------

@app.post("/api/products", response_model=ProductResponse, status_code=status.HTTP_201_CREATED)
def create_product(product_data: ProductCreate, db: Session = Depends(get_db)):
    if db.get(Category, product_data.category_id) is None:
        raise HTTPException(status_code=404, detail="Категорію не знайдено")

    product = Product(**product_data.model_dump())
    db.add(product)
    try:
        db.commit()
        db.refresh(product)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="SKU вже використовується або порушено обмеження бази даних")
    return product


@app.get("/api/products", response_model=list[ProductResponse])
def get_products(active_only: bool = True, db: Session = Depends(get_db)):
    query = select(Product)
    if active_only:
        query = query.where(Product.is_active.is_(True))
    return db.scalars(query.order_by(Product.id)).all()


@app.get("/api/products/{product_id}", response_model=ProductResponse)
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Товар не знайдено")
    return product


@app.patch("/api/products/{product_id}", response_model=ProductResponse)
def update_product(product_id: int, product_data: ProductUpdate, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Товар не знайдено")

    update_data = product_data.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(status_code=422, detail="Не передано жодного поля для оновлення")

    for field in ("category_id", "name", "brand", "price", "stock_quantity", "is_active"):
        if field in update_data and update_data[field] is None:
            raise HTTPException(status_code=422, detail=f"Поле {field} не може бути порожнім")

    if "category_id" in update_data and db.get(Category, update_data["category_id"]) is None:
        raise HTTPException(status_code=404, detail="Нову категорію не знайдено")

    for field, value in update_data.items():
        setattr(product, field, value)

    try:
        db.commit()
        db.refresh(product)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Не вдалося оновити товар: перевір SKU та обмеження бази")
    return product


@app.delete("/api/products/{product_id}", response_model=ProductResponse)
def deactivate_product(product_id: int, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Товар не знайдено")

    product.is_active = False
    db.commit()
    db.refresh(product)
    return product


# ---------- ЗБІРКИ ПК ----------

@app.post("/api/builds", response_model=BuildResponse, status_code=status.HTTP_201_CREATED)
def create_build(build_data: BuildCreate, db: Session = Depends(get_db)):
    build = Build(**build_data.model_dump())
    db.add(build)
    try:
        db.commit()
        db.refresh(build)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Збірка з таким URL вже існує")
    return build


@app.get("/api/builds", response_model=list[BuildResponse])
def get_builds(db: Session = Depends(get_db)):
    return db.scalars(select(Build).order_by(Build.id)).all()


@app.get("/api/builds/{build_id}", response_model=BuildDetailResponse)
def get_build(build_id: int, db: Session = Depends(get_db)):
    build = db.get(Build, build_id)
    if build is None:
        raise HTTPException(status_code=404, detail="Збірку не знайдено")

    total_price = sum(
        (c.product.price * c.quantity for c in build.components if c.is_default),
        Decimal("0.00"),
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


@app.post("/api/builds/{build_id}/components", response_model=BuildComponentResponse, status_code=status.HTTP_201_CREATED)
def add_build_component(build_id: int, component_data: BuildComponentCreate, db: Session = Depends(get_db)):
    build = db.get(Build, build_id)
    if build is None:
        raise HTTPException(status_code=404, detail="Збірку не знайдено")

    product = db.get(Product, component_data.product_id)
    if product is None:
        raise HTTPException(status_code=404, detail="Товар не знайдено")
    if not product.is_active:
        raise HTTPException(status_code=400, detail="Цей товар неактивний")

    existing_default = db.scalar(
        select(BuildComponent).where(
            BuildComponent.build_id == build_id,
            BuildComponent.component_type == component_data.component_type,
            BuildComponent.is_default.is_(True),
        )
    )

    if component_data.is_default and existing_default is not None:
        raise HTTPException(status_code=409, detail="Для цього типу комплектуючих вже є стандартний варіант")
    if not component_data.is_default and existing_default is None:
        raise HTTPException(status_code=409, detail="Спочатку потрібно додати стандартну комплектуючу")

    component = BuildComponent(build_id=build_id, **component_data.model_dump())
    db.add(component)
    try:
        db.commit()
        db.refresh(component)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Ця комплектуюча вже додана до збірки")
    return component


@app.get("/api/builds/{build_id}/components", response_model=list[BuildComponentResponse])
def get_build_components(build_id: int, db: Session = Depends(get_db)):
    if db.get(Build, build_id) is None:
        raise HTTPException(status_code=404, detail="Збірку не знайдено")

    return db.scalars(
        select(BuildComponent)
        .where(BuildComponent.build_id == build_id)
        .order_by(BuildComponent.id)
    ).all()


# ---------- ЗАМОВЛЕННЯ ----------

@app.post("/api/orders", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def create_order(order_data: OrderCreate, db: Session = Depends(get_db)):
    order = Order(
        customer_name=order_data.customer_name,
        phone=order_data.phone,
        email=order_data.email,
        city=order_data.city,
        total_price=Decimal("0.00"),
    )

    for item in order_data.items:
        product = db.get(Product, item.product_id)
        if product is None or not product.is_active:
            raise HTTPException(status_code=404, detail=f"Товар ID {item.product_id} не знайдено")

        order.total_price += product.price * item.quantity
        order.items.append(
            OrderItem(
                product_id=product.id,
                product_name=product.name,
                price=product.price,
                quantity=item.quantity,
            )
        )

    db.add(order)
    try:
        db.commit()
        db.refresh(order)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(status_code=500, detail="Помилка збереження замовлення")

    send_telegram_notification(order)
    return order


@app.get("/api/orders", response_model=list[OrderResponse])
def get_orders(db: Session = Depends(get_db), _: str = Depends(verify_admin)):
    return db.scalars(select(Order).order_by(Order.created_at.desc())).all()


@app.patch("/api/orders/{order_id}", response_model=OrderResponse)
def update_order_status(order_id: int, status_data: OrderStatusUpdate, db: Session = Depends(get_db), _: str = Depends(verify_admin)):
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Замовлення не знайдено")

    order.status = status_data.status
    try:
        db.commit()
        db.refresh(order)
    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(status_code=500, detail="Помилка оновлення замовлення")
    return order

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.models import Build
from app.schemas import (
    BuildCreate,
    BuildResponse
)
from app.models import Category, Product, Build, BuildComponent

from app.database import get_db
from app.models import Category, Product 
from app.schemas import CategoryCreate, CategoryResponse

from app.database import SessionLocal, engine

from app.schemas import (
    CategoryCreate,
    CategoryResponse,
    ProductCreate,
    ProductResponse,
    ProductUpdate,
    BuildCreate,
    BuildResponse,
    BuildComponentCreate,
    BuildComponentResponse
)


# Визначаємо шлях до папки app
BASE_DIR = Path(__file__).resolve().parent


# Створюємо FastAPI-додаток
app = FastAPI(
    title="КомпNext",
    description="Інтернет-магазин комп'ютерних комплектуючих",
    version="0.1.0"
)


# Підключаємо папку зі статичними файлами
app.mount(
    "/static",
    StaticFiles(directory=BASE_DIR / "static"),
    name="static"
)


# Підключаємо HTML-шаблони
templates = Jinja2Templates(
    directory=BASE_DIR / "templates"
)


# Головна сторінка
@app.get("/", response_class=HTMLResponse)
def home(request: Request):

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "page_title": "Готовий оновити свій ПК?"
        }
    )


# Сторінка каталогу
@app.get("/catalog", response_class=HTMLResponse)
def catalog(request: Request):

    return templates.TemplateResponse(
        request=request,
        name="placeholder.html",
        context={
            "page_title": "Каталог",
            "heading": "Каталог комплектуючих",
            "description": "Тут незабаром з'являться наші товари."
        }
    )


# Сторінка Про нас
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

# Перевірка працездатності API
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

@app.post(
    "/api/categories",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED
)
def create_category(
    category_data: CategoryCreate,
    db: Session = Depends(get_db)
):

    # Створюємо об'єкт категорії
    new_category = Category(
        name=category_data.name,
        slug=category_data.slug,
        description=category_data.description
    )

    # Додаємо категорію до сесії
    db.add(new_category)

    try:
        # Зберігаємо зміни в PostgreSQL
        db.commit()

        # Отримуємо ID створеної категорії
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
    response_model=list[CategoryResponse],
)
def get_categories(db: Session = Depends(get_db)):

    query = select(Category).order_by(Category.id)
    categories = db.scalars(query).all()
    return categories

@app.post("/api/products", response_model=ProductResponse, status_code=201)
def create_product(
    product_data: ProductCreate,
    db: Session = Depends(get_db)
):

    # Перевіряємо, чи існує така категорія
    category = db.get(Category, product_data.category_id)

    if category is None:
        raise HTTPException(
            status_code=404,
            detail="Категорію не знайдено"
        )

    # Створюємо новий товар
    new_product = Product(
        **product_data.model_dump()
    )

    # Додаємо товар до сесії
    db.add(new_product)

    try:
        # Зберігаємо товар у PostgreSQL
        db.commit()

        # Отримуємо ID та інші значення з бази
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
    db: Session = Depends(get_db)
):

    # Формуємо SQL-запит
    query = select(Product).order_by(Product.id)

    # Виконуємо запит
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

    # Шукаємо товар за його ID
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

    # Знаходимо товар
    product = db.get(Product, product_id)

    if product is None:
        raise HTTPException(
            status_code=404,
            detail="Товар не знайдено"
        )

    # Отримуємо тільки передані користувачем поля
    update_data = product_data.model_dump(
        exclude_unset=True
    )

    if not update_data:
        raise HTTPException(
            status_code=422,
            detail="Не передано жодного поля для оновлення"
        )

    # Перевіряємо, що обов'язкові поля не стали None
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

    # Перевіряємо нову категорію, якщо її змінюють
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

    # Змінюємо передані поля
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

    # Деактивуємо товар
    product.is_active = False

    db.commit()
    db.refresh(product)

    return product

@app.post(
    "/api/builds",
    response_model=BuildResponse,
    status_code=status.HTTP_201_CREATED
)
def create_build(
    build_data: BuildCreate,
    db: Session = Depends(get_db)
):

    # Створюємо нову збірку
    new_build = Build(
        **build_data.model_dump()
    )

    # Додаємо до сесії
    db.add(new_build)

    try:
        # Зберігаємо в PostgreSQL
        db.commit()

        # Оновлюємо об'єкт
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
    response_model=BuildResponse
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

    return build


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

    # Перевіряємо, чи існує збірка
    build = db.get(Build, build_id)

    if build is None:
        raise HTTPException(
            status_code=404,
            detail="Збірку не знайдено"
        )

    # Перевіряємо, чи існує товар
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

    # Шукаємо стандартну комплектуючу такого типу
    existing_default = db.scalar(
        select(BuildComponent).where(
            BuildComponent.build_id == build_id,
            BuildComponent.component_type == component_data.component_type,
            BuildComponent.is_default.is_(True)
        )
    )

    # Перевіряємо, чи можна додати комплектуючу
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

    # Створюємо запис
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

    # Перевіряємо наявність збірки
    build = db.get(Build, build_id)

    if build is None:
        raise HTTPException(
            status_code=404,
            detail="Збірку не знайдено"
        )

    # Отримуємо всі комплектуючі цієї збірки
    query = (
        select(BuildComponent)
        .where(BuildComponent.build_id == build_id)
        .order_by(BuildComponent.id)
    )

    components = db.scalars(query).all()

    return components


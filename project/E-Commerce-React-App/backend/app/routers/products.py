import json
from pathlib import Path
from typing import Annotated
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

try:
    from ..database import Database
    from .auth import UserOutput, get_current_user
except ImportError:
    from database import Database
    from routers.auth import UserOutput, get_current_user

router = APIRouter(prefix="/products", tags=["Products"])

DB_JSON_PATH = Path(__file__).resolve().parents[3] / "db.json"

NonEmptyStr = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)
]


def _validate_image_url(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        return ""
    parsed = urlparse(cleaned)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Image URL must start with http:// or https://")
    return cleaned


class ProductCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: NonEmptyStr
    brand: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
    ]
    category: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)
    ] = "Electronics"
    budget: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)
    ] = "Medium"
    image: str = Field(default="", max_length=500)
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
    ]
    deliveryTime: Annotated[str, Field(default="3-5 Days", max_length=50)]
    warranty: Annotated[str, Field(default="1 Year", max_length=50)]
    rating: float = Field(default=4.0, ge=0.0, le=5.0)
    price: float = Field(default=0.0, ge=0.0, le=10_000_000.0)
    stock: int = Field(default=10, ge=0, le=1_000_000)
    currency: Annotated[str, Field(default="INR", max_length=10)]
    highlight: Annotated[str, Field(default="", max_length=120)]
    color: Annotated[str, Field(default="", max_length=50)]
    features: list[Annotated[str, Field(max_length=120)]] = Field(default_factory=list)

    @field_validator("image")
    @classmethod
    def check_image_url(cls, value: str) -> str:
        return _validate_image_url(value)


class ProductUpdate(ProductCreate):
    model_config = ConfigDict(extra="ignore")


class ProductOutput(BaseModel):
    id: int
    name: str
    brand: str
    category: str
    budget: str
    image: str
    description: str
    deliveryTime: str
    warranty: str
    rating: float
    price: float
    stock: int
    currency: str
    highlight: str
    color: str
    features: list[str]


def _ensure_products_table(db: Database) -> None:
    with db.cursor() as cursor:
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS products (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(150) NOT NULL,
                brand VARCHAR(100) NOT NULL,
                category VARCHAR(60) NOT NULL DEFAULT 'Electronics',
                budget VARCHAR(30) NOT NULL DEFAULT 'Medium',
                image VARCHAR(500) NOT NULL DEFAULT '',
                description TEXT NOT NULL,
                delivery_time VARCHAR(50) NOT NULL DEFAULT '3-5 Days',
                warranty VARCHAR(50) NOT NULL DEFAULT '1 Year',
                rating DECIMAL(2, 1) NOT NULL DEFAULT 4.0,
                price DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
                stock INT NOT NULL DEFAULT 10,
                currency VARCHAR(10) NOT NULL DEFAULT 'INR',
                highlight VARCHAR(120) NOT NULL DEFAULT '',
                color VARCHAR(50) NOT NULL DEFAULT '',
                features JSON NOT NULL,
                created_by INT NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
            )
            """
        )
        cursor.execute("SELECT COUNT(*) FROM products")
        (count,) = cursor.fetchone()
        if count == 0 and DB_JSON_PATH.exists():
            try:
                seed_data = json.loads(DB_JSON_PATH.read_text(encoding="utf-8"))
                for item in seed_data.get("products", []):
                    cursor.execute(
                        """
                        INSERT INTO products (
                            name, brand, category, budget, image, description,
                            delivery_time, warranty, rating, price, stock,
                            currency, highlight, color, features
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            item.get("name", ""),
                            item.get("brand", ""),
                            item.get("category", "Electronics"),
                            item.get("budget", "Medium"),
                            item.get("image", ""),
                            item.get("description", ""),
                            item.get("deliveryTime", "3-5 Days"),
                            item.get("warranty", "1 Year"),
                            float(item.get("rating", 4.0)),
                            float(item.get("price", 0)),
                            int(item.get("stock", 10)),
                            item.get("currency", "INR"),
                            item.get("highlight", ""),
                            item.get("color", ""),
                            json.dumps(item.get("features", [])),
                        ),
                    )
            except (OSError, json.JSONDecodeError, ValueError):
                pass
    db.commit()


def _row_to_product(row: dict) -> ProductOutput:
    raw_features = row.get("features")
    if isinstance(raw_features, str):
        try:
            features = json.loads(raw_features)
        except json.JSONDecodeError:
            features = []
    elif isinstance(raw_features, list):
        features = raw_features
    else:
        features = []

    return ProductOutput(
        id=row["id"],
        name=row["name"],
        brand=row["brand"],
        category=row["category"],
        budget=row["budget"],
        image=row["image"],
        description=row["description"],
        deliveryTime=row["delivery_time"],
        warranty=row["warranty"],
        rating=float(row["rating"]),
        price=float(row["price"]),
        stock=int(row["stock"]),
        currency=row["currency"],
        highlight=row["highlight"],
        color=row["color"],
        features=[str(f) for f in features],
    )


@router.get("", response_model=list[ProductOutput])
def list_products(db: Database):
    _ensure_products_table(db)
    with db.cursor(dictionary=True) as cursor:
        cursor.execute(
            """
            SELECT id, name, brand, category, budget, image, description,
                   delivery_time, warranty, rating, price, stock,
                   currency, highlight, color, features
            FROM products
            ORDER BY id DESC
            """
        )
        rows = cursor.fetchall()
    return [_row_to_product(row) for row in rows]


@router.get("/{product_id}", response_model=ProductOutput)
def get_product(product_id: int, db: Database):
    _ensure_products_table(db)
    with db.cursor(dictionary=True) as cursor:
        cursor.execute(
            """
            SELECT id, name, brand, category, budget, image, description,
                   delivery_time, warranty, rating, price, stock,
                   currency, highlight, color, features
            FROM products
            WHERE id = %s
            """,
            (product_id,),
        )
        row = cursor.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return _row_to_product(row)


@router.post("", response_model=ProductOutput, status_code=201)
def create_product(
    payload: ProductCreate,
    db: Database,
    current_user: Annotated[UserOutput, Depends(get_current_user)],
):
    _ensure_products_table(db)
    with db.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO products (
                name, brand, category, budget, image, description,
                delivery_time, warranty, rating, price, stock,
                currency, highlight, color, features, created_by
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                payload.name,
                payload.brand,
                payload.category,
                payload.budget,
                payload.image,
                payload.description,
                payload.deliveryTime,
                payload.warranty,
                payload.rating,
                payload.price,
                payload.stock,
                payload.currency,
                payload.highlight,
                payload.color,
                json.dumps(payload.features),
                current_user.id,
            ),
        )
        product_id = cursor.lastrowid
    db.commit()
    return get_product(product_id, db)


@router.put("/{product_id}", response_model=ProductOutput)
def update_product(
    product_id: int,
    payload: ProductUpdate,
    db: Database,
    current_user: Annotated[UserOutput, Depends(get_current_user)],
):
    _ensure_products_table(db)
    with db.cursor() as cursor:
        cursor.execute(
            """
            UPDATE products
            SET name = %s,
                brand = %s,
                category = %s,
                budget = %s,
                image = %s,
                description = %s,
                delivery_time = %s,
                warranty = %s,
                rating = %s,
                price = %s,
                stock = %s,
                currency = %s,
                highlight = %s,
                color = %s,
                features = %s
            WHERE id = %s
            """,
            (
                payload.name,
                payload.brand,
                payload.category,
                payload.budget,
                payload.image,
                payload.description,
                payload.deliveryTime,
                payload.warranty,
                payload.rating,
                payload.price,
                payload.stock,
                payload.currency,
                payload.highlight,
                payload.color,
                json.dumps(payload.features),
                product_id,
            ),
        )
        if cursor.rowcount == 0:
            db.rollback()
            raise HTTPException(status_code=404, detail="Product not found")
    db.commit()
    return get_product(product_id, db)


@router.delete("/{product_id}", status_code=204)
def delete_product(
    product_id: int,
    db: Database,
    current_user: Annotated[UserOutput, Depends(get_current_user)],
):
    _ensure_products_table(db)
    with db.cursor() as cursor:
        cursor.execute("DELETE FROM products WHERE id = %s", (product_id,))
        if cursor.rowcount == 0:
            db.rollback()
            raise HTTPException(status_code=404, detail="Product not found")
    db.commit()
    return Response(status_code=204)

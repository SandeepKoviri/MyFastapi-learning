import os
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Literal

import mysql.connector
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Query
from mysql.connector import Error, MySQLConnection
from pydantic import BaseModel, ConfigDict, Field, model_validator

load_dotenv(Path(__file__).resolve().parent / ".env")

app = FastAPI(title="Ecommerce Product with Categories API - MYSQL")

# Pydantic models
ProductName = Annotated[str, Field(min_length=2, max_length=50)]
Price = Annotated[Decimal, Field(gt=0, max_digits=10, decimal_places=2)]
Stock = Annotated[int, Field(ge=0)]


class ProductInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: ProductName
    price: Price
    stock: Stock


class Product(ProductInput):
    id: int


class ProductPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: ProductName | None = None
    price: Price | None = None
    stock: Stock | None = None

    @model_validator(mode="after")
    def validate_changes(self):
        changes = self.model_dump(exclude_unset=True)
        if not changes:
            raise ValueError("Provide at least one field to update")
        if any(value is None for value in changes.values()):
            raise ValueError("Updated fields cannot be null")
        return self


class Category(BaseModel):
    id: int
    name: str


class CatalogProduct(Product):
    category_id: int | None = None
    category_name: str | None = None


# Database Connection
def get_db():
    try:
        connection = mysql.connector.connect(
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.environ["DB_USER"],
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME"),
        )
    except (Error, KeyError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=500,
            detail="Database Connection Failed",
        ) from exc
    try:
        yield connection
    finally:
        connection.close()


Database = Annotated[MySQLConnection, Depends(get_db)]

CATALOG_SELECT = """
SELECT p.id, p.name, p.price, p.stock, p.category_id,
       c.name AS category_name
FROM products AS p
LEFT JOIN categories AS c ON c.id = p.category_id
""".strip()

SORT_OPTIONS = {
    "id_asc": "p.id ASC",
    "price_asc": "p.price ASC, p.id ASC",
    "price_desc": "p.price DESC, p.id ASC",
}
SortOrder = Literal["id_asc", "price_asc", "price_desc"]


def find_product(cursor, product_id: int):
    """Find a single product joined with its category."""
    cursor.execute(
        f"{CATALOG_SELECT} WHERE p.id = %s",
        (product_id,),
    )
    product = cursor.fetchone()
    if product is None:
        raise HTTPException(status_code=404, detail="Product not Found")
    return product


def save_product(product_id: int, changes: dict, db: Database) -> CatalogProduct:
    """Update an existing product inside a transaction and return the catalog row."""
    try:
        with db.cursor(dictionary=True, buffered=True) as cursor:
            cursor.execute(
                "SELECT id, name, price, stock FROM products WHERE id = %s FOR UPDATE",
                (product_id,),
            )
            current = cursor.fetchone()
            if current is None:
                raise HTTPException(status_code=404, detail="Product not found")

            updated = Product.model_validate({**current, **changes})
            cursor.execute(
                """
                UPDATE products
                SET name = %s, price = %s, stock = %s
                WHERE id = %s
                """,
                (updated.name, updated.price, updated.stock, product_id),
            )
            db.commit()
            return find_product(cursor, product_id)
    except (Error, HTTPException):
        db.rollback()
        raise


# Category & Read Routes
@app.get("/categories", response_model=list[Category])
def list_categories(db: Database):
    with db.cursor(dictionary=True) as cursor:
        cursor.execute("SELECT id, name FROM categories ORDER BY name")
        return cursor.fetchall()


@app.get("/products", response_model=list[CatalogProduct])
def list_products(
    db: Database,
    category_id: Annotated[int | None, Query(ge=1)] = None,
    q: Annotated[str | None, Query(min_length=1, max_length=50)] = None,
    max_price: Annotated[Decimal | None, Query(gt=0)] = None,
    in_stock: bool | None = None,
    sort: SortOrder = "id_asc",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 10,
):
    conditions = []
    values = []
    if category_id is not None:
        conditions.append("p.category_id = %s")
        values.append(category_id)
    if q is not None and q.strip():
        conditions.append("LOCATE(LOWER(%s), LOWER(p.name)) > 0")
        values.append(q.strip())
    if max_price is not None:
        conditions.append("p.price <= %s")
        values.append(max_price)
    if in_stock is not None:
        conditions.append("p.stock > 0" if in_stock else "p.stock = 0")

    sql = CATALOG_SELECT
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)

    offset = (page - 1) * page_size
    sql += f" ORDER BY {SORT_OPTIONS[sort]} LIMIT %s OFFSET %s"
    values.extend([page_size, offset])

    with db.cursor(dictionary=True) as cursor:
        cursor.execute(sql, tuple(values))
        return cursor.fetchall()


@app.get("/products/{product_id}", response_model=CatalogProduct)
def get_product(product_id: int, db: Database):
    with db.cursor(dictionary=True) as cursor:
        return find_product(cursor, product_id)


# Write Routes
@app.post("/products", response_model=CatalogProduct, status_code=201)
def create_product(data: ProductInput, db: Database):
    try:
        with db.cursor(dictionary=True) as cursor:
            cursor.execute(
                "INSERT INTO products (name, price, stock) VALUES (%s, %s, %s)",
                (data.name, data.price, data.stock),
            )
            product_id = cursor.lastrowid
            db.commit()
            return find_product(cursor, product_id)
    except Error:
        db.rollback()
        raise


@app.put("/products/{product_id}", response_model=CatalogProduct)
def replace_product(product_id: int, data: ProductInput, db: Database):
    return save_product(product_id, data.model_dump(), db)


@app.patch("/products/{product_id}", response_model=CatalogProduct)
def update_product(product_id: int, data: ProductPatch, db: Database):
    changes = data.model_dump(exclude_unset=True)
    return save_product(product_id, changes, db)


@app.delete("/products/{product_id}")
def delete_product(product_id: int, db: Database):
    try:
        with db.cursor() as cursor:
            cursor.execute(
                "DELETE FROM products WHERE id = %s",
                (product_id,),
            )
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Product not found")
        db.commit()
    except (Error, HTTPException):
        db.rollback()
        raise
    return {"message": f"Product {product_id} deleted successfully."}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, port=8007)
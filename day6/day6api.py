import mysql.connector
from dotenv import dotenv_values
from fastapi import FastAPI,HTTPException,Depends
from pydantic import BaseModel,Field
from decimal import Decimal
from pathlib import Path
from typing import Annotated

env_file = Path(__file__).resolve().with_name(".env")
if not env_file.exists():
    raise SystemExit(f"{env_file} not found")

config = dotenv_values(env_file)
#print(config)
required = ("DB_USER", "DB_PASSWORD", "DB_NAME")
missing = [key for key in required if not config.get(key)]
if missing:
    raise SystemExit(f"Missing required environment variables: {', '.join(missing)}")

app = FastAPI(title="E-commerce API - MySQL", description="A simple FastAPI application that connects to a MySQL database.", version="1.0.0")
class ProductInput(BaseModel):
    model_config = {'extra': 'forbid'}
    name: str | None = Field(default=None, min_length=1, max_length=100)
    price: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    stock: int | None = Field(default=None, ge=0)
class Product(ProductInput):
    id: int
def get_db():
    with mysql.connector.connect(
        host=config.get("DB_HOST"),
        port=int(config.get("DB_PORT")),
        user=config["DB_USER"],
        password=config["DB_PASSWORD"],
        database=config["DB_NAME"]
    ) as connection:
        yield connection

Database = Annotated[mysql.connector.connection.MySQLConnection, Depends(get_db)]

@app.get("/")
def home():
    return {"message": "Welcome to the E-commerce API!"}

@app.get("/products", response_model=list[Product])
def list_products(db: Database):
    with db.cursor(dictionary=True) as cursor:
        cursor.execute("SELECT id, name, price, stock FROM products ORDER BY id;")
        products = cursor.fetchall()
        return [Product(**product) for product in products]
    
@app.post("/products", response_model=Product)
def create_product(data: ProductInput, db: Database):
    try:
        with db.cursor() as cursor:
            cursor.execute(
                "INSERT INTO products(name,price,stock) VALUES (%s,%s,%s)",
                (data.name,data.price,data.stock)
            )
            product_id=cursor.lastrowid
        db.commit()
    except mysql.connector.Error:
        db.rollback()
        raise
    return Product(id=product_id,**data.model_dump())

#put ,patch,delete methods
def save_product(product_id: int ,changes: dict,db:Database) -> Product:
    try:
        with db.cursor(dictionary=True, buffered=True) as cursor:
            cursor.execute(
                """SELECT id,name,price,stock FROM products WHERE id=%s for update""",
                (product_id,)
            )
            current = cursor.fetchone()
            if current is None:
                raise HTTPException(status_code=404, detail="Product not found")
            updated = Product.model_validate({**current, **changes})
            cursor.execute(
                """UPDATE products SET name=%s, price=%s, stock=%s WHERE id=%s""",
                (updated.name, updated.price, updated.stock, product_id)
            )
        db.commit()
        return updated
    except (mysql.connector.Error, HTTPException):
        db.rollback()
        raise
@app.put("/products/{product_id}")
def replace_product(product_id: int, data: ProductInput, db: Database):
    return save_product(product_id, data.model_dump(), db)


@app.patch("/products/{product_id}", response_model=ProductInput)
def update_product(product_id: int, data: ProductInput, db: Database):
    changes = data.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="No changes provided")
    if any(value is None for value in changes.values()):
        raise HTTPException(status_code=422, detail="Fields cannot be set to None")
    return save_product(product_id, changes, db)


@app.delete("/products/{product_id}")
def delete_product(product_id: int, db: Database):
    try:
        with db.cursor() as cursor:
            cursor.execute(
                "DELETE FROM products WHERE id=%s",
                (product_id,)
            )
            if cursor.rowcount == 0:
                raise HTTPException(status_code=404, detail="Product not found")
        db.commit()
    except (mysql.connector.Error, HTTPException):
        db.rollback()
        raise
    return {"message": f"Product {product_id} deleted successfully."}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8007)

'''
Pydantic is Python data validation and serilization

def calculate_total(price:float,qty:int):
    return price * qty
# print(calculate_total(245,2))

#Defining a product model


from pydantic import BaseModel,Field
class Product(BaseModel):
    name:str = Field(min_length=5)
    price : float = Field(gt=0)
    stock:int = Field(ge=0)
products = Product(name="Laptop",price=45000,stock=5)
print(products)
print(type(products))
print(products.model_dump())
print(type(products.model_dump()))

#Frontend input may be missing or malformed,Validate the API
#boundary before business logic runs..
'''
#HTTP Methods through Product Catalog --> GET,POST,PUT
from fastapi import FastAPI,HTTPException
from pydantic import BaseModel,Field
import uvicorn
app = FastAPI(title="E-Commerce API",description="This is a sample E-Commerce API",version="1.0.1")
class ProductInput(BaseModel):
    name:str = Field(min_length=2,max_length=100)
    price:float = Field(gt=0)
    stock:int = Field(ge=0)
class Product(ProductInput):
    id:int 
products:dict[int,Product] = {}
@app.get("/")
def home():
    return {"message":"Welcome to E-Commerce API"}
@app.get("/products",response_model=list[Product])
def list_products():
    return list(products.values())
@app.get('/products/{product_id}',response_model=Product)
def get_product(product_id:int):
    if product_id not in products:
        raise HTTPException(status_code=404,
                            detail="Product not Found")
    return products[product_id]

@app.post("/products",response_model=Product,status_code=201)
def create_product(data:ProductInput):
    product_id = len(products) + 1
    product = Product(id=product_id,**data.model_dump())
    products[product_id] = product
    return product
@app.put("/products/{product_id}",response_model=Product)
def replace_product(product_id:int,data:ProductInput):
    if product_id not in products:
        raise HTTPException(status_code=404,
                            detail="Product not found")
    product = Product(id=product_id,**data.model_dump())
    products[product_id]=product
    return product

if __name__ == "__main__":
    uvicorn.run(app,port=8007)
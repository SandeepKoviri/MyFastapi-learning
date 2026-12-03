#synchronous execution and asynchronous execution
# sync --> functions wait for each other to complete before moving on to the next one 
# async --> functions can run in parallel and don't wait for each other to complete before moving on to the next one

# import time

# def task1(name):
#     """ to illustrate basic execution """
#     time.sleep(4)
#     print(name, "task1 completed")

# task1("order for sandy")
# task1("order for jenny")
# task1("order for jessica")
# print("done")

#concurrent execution using asyncio

# import asyncio

# async def task1(name):
#     """ to illustrate basic execution """
#     await asyncio.sleep(4)
#     print(name, "task1 completed")

# async def main():
#     await asyncio.gather(
#         task1("order for sandy"),
#         task1("order for jenny"),
#         task1("order for jessica")
#     )
#     print("done")

# asyncio.run(main())

#use asyn def with non-blocking,awaiting libraries... --> fastapi
#FastAPI run ordinary route functions , in a threadpool..
#Pydantic --> python data validation and serialization library


from fastapi import FastAPI
import uvicorn
app = FastAPI(title="welcome")

@app.get("/")
def home():
    return "Hello Everyone this is sandy"

if __name__ == "__main__":
    uvicorn.run(app)
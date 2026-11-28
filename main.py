from fastapi import FastAPI,Request
from fastapi.responses import JSONResponse
from database import engine
from models import Base

from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from tasks import router

app=FastAPI()
app.mount("/frontend", StaticFiles(directory="frontend"), name="frontend")
@app.on_event('startup')
async def on():
    async with engine.begin() as con: #type:ignore
        await con.run_sync(Base.metadata.create_all)

app.include_router(router)

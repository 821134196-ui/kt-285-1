from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from common.config import settings
from common.database import init_db
from common.exceptions import BusinessException
from api.routes import (
    order_router, engineer_router, dispatch_router,
    fulfillment_router, sla_router, spares_router, settlement_router,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="上门家政/维修现场服务调度系统 API",
    description="家政、家电维修、宽带安装等派工程师上门业务的后端调度系统",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(BusinessException)
async def business_exception_handler(request: Request, exc: BusinessException):
    return JSONResponse(
        status_code=200,
        content={
            "code": exc.code,
            "message": exc.message,
            "data": None,
        },
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={
            "code": 500,
            "message": f"系统内部错误: {str(exc)}",
            "data": None,
        },
    )


app.include_router(order_router)
app.include_router(engineer_router)
app.include_router(dispatch_router)
app.include_router(fulfillment_router)
app.include_router(sla_router)
app.include_router(spares_router)
app.include_router(settlement_router)


@app.get("/api/v1/health", summary="健康检查")
async def health_check():
    return {
        "code": 0,
        "message": "success",
        "data": {
            "status": "running",
            "version": "1.0.0",
        },
    }


@app.get("/", summary="根路径")
async def root():
    return {
        "name": "上门家政/维修现场服务调度系统",
        "version": "1.0.0",
        "docs": "/docs",
        "redoc": "/redoc",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
    )

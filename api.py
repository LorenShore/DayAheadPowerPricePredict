"""
Step 5: 预测服务API
提供REST API供前端调用

POST /predict - 输入特征，输出96点价格预测
GET /health - 服务健康状态
GET /model_info - 模型版本、训练日期、特征数量
"""

import logging
from pathlib import Path
from datetime import datetime
from typing import Optional
from contextlib import asynccontextmanager

import pickle
import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import uvicorn


MODEL_DIR = Path("F:/MyProjects/日前市场电价预测模型/models")
OUTPUT_DIR = Path("F:/MyProjects/日前市场电价预测模型")

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

model = None
scaler = None


def load_model():
    global model, scaler

    model_path = MODEL_DIR / "lightgbm_smp.pkl"
    scaler_path = MODEL_DIR / "scaler.pkl"

    if not model_path.exists():
        raise RuntimeError(f"模型文件不存在: {model_path}")

    if not scaler_path.exists():
        raise RuntimeError(f"标准化器文件不存在: {scaler_path}")

    with open(model_path, "rb") as f:
        model = pickle.load(f)

    with open(scaler_path, "rb") as f:
        scaler = pickle.load(f)

    logger.info("模型加载成功")


FEATURE_COLUMNS = [
    "hour",
    "minute",
    "day_of_week",
    "day_of_month",
    "month",
    "is_weekend",
    "quarter",
    "price_t-24",
    "price_t-48",
    "price_t-168",
    "price_t-1",
]


class FeatureInput(BaseModel):
    date: str = Field(..., description="预测日期 YYYY-MM-DD")
    price_t_24: Optional[float] = Field(None, description="24小时前的价格")
    price_t_48: Optional[float] = Field(None, description="48小时前的价格")
    price_t_168: Optional[float] = Field(None, description="168小时前（上周）的价格")


class PredictionResult(BaseModel):
    time: str
    price: float


class PredictResponse(BaseModel):
    success: bool
    date: str
    predictions: list[PredictionResult]
    metadata: dict


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        load_model()
        logger.info("API服务启动成功")
    except Exception as e:
        logger.error(f"启动失败: {e}")
        raise
    yield


app = FastAPI(
    title="日前电价预测API",
    description="预测次日96点系统边际价格",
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


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "model_loaded": model is not None,
    }


@app.get("/model_info")
async def get_model_info():
    if model is None:
        raise HTTPException(status_code=503, detail="模型未加载")

    return {
        "model_version": "1.0.0",
        "model_type": "LightGBM",
        "feature_count": len(FEATURE_COLUMNS),
        "features": FEATURE_COLUMNS,
        "training_date": "2026-05-12",
    }


@app.post("/predict", response_model=PredictResponse)
async def predict(input_data: FeatureInput):
    if model is None:
        raise HTTPException(status_code=503, detail="模型未加载")

    try:
        pred_date = datetime.strptime(input_data.date, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail="日期格式错误，请使用YYYY-MM-DD")

    predictions = []
    prev_price = 0.0

    for time_idx in range(96):
        hour = time_idx // 4
        minute = (time_idx % 4) * 15

        features = {
            "hour": float(hour),
            "minute": float(minute),
            "day_of_week": float(pred_date.weekday()),
            "day_of_month": float(pred_date.day),
            "month": float(pred_date.month),
            "is_weekend": 1.0 if pred_date.weekday() >= 5 else 0.0,
            "quarter": float((pred_date.month - 1) // 3 + 1),
            "price_t-24": input_data.price_t_24 if input_data.price_t_24 else prev_price,
            "price_t-48": input_data.price_t_48 if input_data.price_t_48 else prev_price,
            "price_t-168": input_data.price_t_168 if input_data.price_t_168 else prev_price,
            "price_t-1": prev_price,
        }

        X = np.array([[features[col] for col in FEATURE_COLUMNS]])
        X_scaled = scaler.transform(X)
        price = model.predict(X_scaled)[0]
        prev_price = price

        time_str = f"{hour:02d}:{minute:02d}"
        predictions.append(PredictionResult(time=time_str, price=float(price)))

    return PredictResponse(
        success=True,
        date=input_data.date,
        predictions=predictions,
        metadata={"model_version": "1.0.0", "features_used": len(FEATURE_COLUMNS)},
    )


class HistoryQuery(BaseModel):
    start_date: str = Field(..., description="开始日期 YYYY-MM-DD")
    end_date: str = Field(..., description="结束日期 YYYY-MM-DD")


class HistoryDataPoint(BaseModel):
    date: str
    time: str
    price: float


class HistoryResponse(BaseModel):
    success: bool
    data: list[HistoryDataPoint]
    count: int


class SensitivityRequest(BaseModel):
    feature: str = Field(..., description="特征名称")


class SensitivityDataPoint(BaseModel):
    feature_value: float
    partial_dependence: float


class SensitivityResponse(BaseModel):
    success: bool
    feature: str
    data: list[SensitivityDataPoint]


@app.post("/sensitivity", response_model=SensitivityResponse)
async def get_sensitivity(input_data: SensitivityRequest):
    if model is None:
        raise HTTPException(status_code=503, detail="模型未加载")

    if input_data.feature not in FEATURE_COLUMNS:
        raise HTTPException(status_code=400, detail=f"未知特征，可选: {', '.join(FEATURE_COLUMNS)}")

    features_path = OUTPUT_DIR / "features.csv"
    if not features_path.exists():
        raise HTTPException(status_code=404, detail="特征数据文件不存在")

    df = pd.read_csv(features_path)
    feature_values = sorted(df[input_data.feature].unique())

    results = []
    for feat_val in feature_values[:20]:
        X_temp = df[FEATURE_COLUMNS].copy()
        X_temp[input_data.feature] = feat_val
        X_scaled = scaler.transform(X_temp.values)
        preds = model.predict(X_scaled)
        pd_value = preds.mean()

        results.append(SensitivityDataPoint(
            feature_value=float(feat_val),
            partial_dependence=float(pd_value)
        ))

    return SensitivityResponse(success=True, feature=input_data.feature, data=results)


@app.post("/history", response_model=HistoryResponse)
async def get_history(input_data: HistoryQuery):
    try:
        start = datetime.strptime(input_data.start_date, "%Y-%m-%d")
        end = datetime.strptime(input_data.end_date, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail="日期格式错误，请使用YYYY-MM-DD")

    features_path = OUTPUT_DIR / "features.csv"
    if not features_path.exists():
        raise HTTPException(status_code=404, detail="特征数据文件不存在")

    data = []
    df = pd.read_csv(features_path)

    for _, row in df.iterrows():
        try:
            date = datetime(2026, int(row['month']), int(row['day_of_month']))
            if start <= date <= end:
                time_str = f"{int(row['hour']):02d}:{int(row['minute']):02d}"
                data.append(HistoryDataPoint(
                    date=date.strftime("%Y-%m-%d"),
                    time=time_str,
                    price=float(row['target'])
                ))
        except (ValueError, KeyError):
            continue

    return HistoryResponse(success=True, data=data, count=len(data))


def main():
    uvicorn.run(app, host="0.0.0.0", port=8000)


if __name__ == "__main__":
    main()
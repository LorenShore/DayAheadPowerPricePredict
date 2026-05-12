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

import pickle
import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import uvicorn


# 配置
MODEL_DIR = Path("F:/MyProjects/日前市场电价预测模型/models")
OUTPUT_DIR = Path("F:/MyProjects/日前市场电价预测模型")

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 加载模型
model = None
scaler = None


def load_model():
    """加载模型和标准化器"""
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


# 特征列名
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
    """预测请求的输入特征验证模型"""
    # 时间特征
    date: str = Field(..., description="预测日期 YYYY-MM-DD")

    # 滞后价格特征（可选，如果不知道可以用None）
    price_t_24: Optional[float] = Field(None, description="24小时前的价格")
    price_t_48: Optional[float] = Field(None, description="48小时前的价格")
    price_t_168: Optional[float] = Field(None, description="168小时前（上周）的价格")

    class Config:
        json_schema_extra = {
            "example": {
                "date": "2026-01-15",
                "price_t_24": 220.5,
                "price_t_48": 215.0,
                "price_t_168": 230.0,
            }
        }


class PredictionResult(BaseModel):
    """预测结果"""
    time: str
    price: float


class PredictResponse(BaseModel):
    """预测响应"""
    success: bool
    date: str
    predictions: list[PredictionResult]
    metadata: dict


# FastAPI应用
app = FastAPI(
    title="日前电价预测API",
    description="预测次日96点系统边际价格",
    version="1.0.0",
)

# CORS配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup_event():
    """启动时加载模型"""
    try:
        load_model()
        logger.info("API服务启动成功")
    except Exception as e:
        logger.error(f"启动失败: {e}")
        raise


@app.get("/health")
async def health_check():
    """健康检查"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "model_loaded": model is not None,
    }


@app.get("/model_info")
async def get_model_info():
    """获取模型信息"""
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
    """预测96点价格

    输入: 日期和滞后价格特征
    输出: 96个时间点的价格预测
    """
    if model is None:
        raise HTTPException(status_code=503, detail="模型未加载")

    try:
        # 解析日期
        pred_date = datetime.strptime(input_data.date, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail="日期格式错误，请使用YYYY-MM-DD")

    # 构建96个时间点的特征
    predictions = []

    # 滚动预测：用前一个预测值作为下一个的 price_t-1
    prev_price = 0.0

    for time_idx in range(96):
        hour = time_idx // 4
        minute = (time_idx % 4) * 15

        # 时间特征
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

        # 转换为模型输入格式
        X = np.array([[features[col] for col in FEATURE_COLUMNS]])

        # 标准化
        X_scaled = scaler.transform(X)

        # 预测
        price = model.predict(X_scaled)[0]

        # 更新时间点滞后特征 (24小时前 = 当前价格，48小时前 = 上一个24小时)
        # 简化处理：每个时间点用前一个预测值滚动
        prev_price = price

        # 时间字符串
        time_str = f"{hour:02d}:{minute:02d}"

        predictions.append(PredictionResult(time=time_str, price=float(price)))

    return PredictResponse(
        success=True,
        date=input_data.date,
        predictions=predictions,
        metadata={
            "model_version": "1.0.0",
            "features_used": len(FEATURE_COLUMNS),
        }
    )


class HistoryQuery(BaseModel):
    """历史查询请求"""
    start_date: str = Field(..., description="开始日期 YYYY-MM-DD")
    end_date: str = Field(..., description="结束日期 YYYY-MM-DD")


class HistoryDataPoint(BaseModel):
    """历史数据点"""
    date: str
    time: str
    price: float


class HistoryResponse(BaseModel):
    """历史数据响应"""
    success: bool
    data: list[HistoryDataPoint]
    count: int


class SensitivityRequest(BaseModel):
    """敏感性分析请求"""
    feature: str = Field(..., description="特征名称: hour, day_of_week, price_t_24等")


class SensitivityDataPoint(BaseModel):
    """敏感性数据点"""
    feature_value: float
    partial_dependence: float


class SensitivityResponse(BaseModel):
    """敏感性分析响应"""
    success: bool
    feature: str
    data: list[SensitivityDataPoint]


@app.post("/sensitivity", response_model=SensitivityResponse)
async def get_sensitivity(input_data: SensitivityRequest):
    """获取特征的偏依赖数据用于可视化

    计算指定特征的Partial Dependence Plot数据
    """
    if model is None:
        raise HTTPException(status_code=503, detail="模型未加载")

    if input_data.feature not in FEATURE_COLUMNS:
        raise HTTPException(
            status_code=400,
            detail=f"未知特征，可选: {', '.join(FEATURE_COLUMNS)}"
        )

    # 读取训练数据的特征范围
    features_path = OUTPUT_DIR / "features.csv"
    if not features_path.exists():
        raise HTTPException(status_code=404, detail="特征数据文件不存在")

    # 加载所有数据
    import pandas as pd
    df = pd.read_csv(features_path)

    # 获取特征的唯一值并排序
    feature_values = sorted(df[input_data.feature].unique())

    # 计算Partial Dependence: 对每个特征值，计算所有样本在该值下的预测平均值
    # 使用一个固定的参考点（特征均值）计算基线
    baseline = df[FEATURE_COLUMNS].mean()

    results = []
    for feat_val in feature_values[:20]:  # 限制最多20个点
        # 创建临时数据，修改目标特征为当前值
        X_temp = df[FEATURE_COLUMNS].copy()
        X_temp[input_data.feature] = feat_val

        # 标准化并预测
        X_scaled = scaler.transform(X_temp.values)
        preds = model.predict(X_scaled)

        # 计算平均偏依赖
        pd_value = preds.mean()

        results.append(SensitivityDataPoint(
            feature_value=float(feat_val),
            partial_dependence=float(pd_value)
        ))

    return SensitivityResponse(
        success=True,
        feature=input_data.feature,
        data=results
    )


@app.post("/history", response_model=HistoryResponse)
async def get_history(input_data: HistoryQuery):
    """获取历史实际价格数据

    从features.csv中读取指定日期范围的数据
    """
    try:
        start = datetime.strptime(input_data.start_date, "%Y-%m-%d")
        end = datetime.strptime(input_data.end_date, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail="日期格式错误，请使用YYYY-MM-DD")

    # 读取features.csv
    features_path = OUTPUT_DIR / "features.csv"
    if not features_path.exists():
        raise HTTPException(status_code=404, detail="特征数据文件不存在")

    data = []
    with open(features_path, "r") as f:
        next(f)  # 跳过表头
        for line in f:
            parts = line.strip().split(",")
            if len(parts) < 12:
                continue

            try:
                hour = int(float(parts[0]))
                minute = int(float(parts[1]))
                day_of_week = int(float(parts[2]))
                day_of_month = int(float(parts[3]))
                month = int(float(parts[4]))
                target = float(parts[11])

                # 构建日期 (假设数据从2026-01-05开始)
                year = 2026
                date = datetime(year, month, day_of_month)
                time_str = f"{hour:02d}:{minute:02d}"

                # 过滤日期范围
                if start <= date <= end:
                    data.append(HistoryDataPoint(
                        date=date.strftime("%Y-%m-%d"),
                        time=time_str,
                        price=target
                    ))
            except (ValueError, IndexError):
                continue

    return HistoryResponse(
        success=True,
        data=data,
        count=len(data)
    )


def main():
    """启动API服务"""
    uvicorn.run(app, host="0.0.0.0", port=8000)


if __name__ == "__main__":
    main()
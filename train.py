"""
Step 4: LightGBM模型训练
训练单一LightGBM模型预测96点价格

使用Walk-Forward交叉验证策略
"""

import json
import logging
import pickle
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.model_selection import TimeSeriesSplit
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, mean_squared_error
import lightgbm as lgb


# 配置
OUTPUT_DIR = Path("F:/MyProjects/日前市场电价预测模型")
MODEL_DIR = OUTPUT_DIR / "models"

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_features() -> Tuple[pd.DataFrame, np.ndarray, List[Dict]]:
    """加载特征数据"""
    X = pd.read_csv(OUTPUT_DIR / "features.csv")
    y = X.pop("target").values

    with open(OUTPUT_DIR / "metadata.json", "r", encoding="utf-8") as f:
        metadata = json.load(f)

    logger.info(f"加载特征: X.shape={X.shape}, y.shape={y.shape}")
    return X, y, metadata


def get_feature_columns() -> List[str]:
    """获取特征列名"""
    return [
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


def filter_valid_samples(X: pd.DataFrame, y: np.ndarray) -> Tuple[pd.DataFrame, np.ndarray]:
    """过滤有完整滞后特征的样本"""
    # 需要t-24以上的滞后特征
    mask = X["price_t-24"].notna() & X["price_t-48"].notna() & X["price_t-168"].notna()
    X_valid = X[mask].copy()
    y_valid = y[mask]

    logger.info(f"过滤后有效样本: {len(X_valid)}/{len(X)} ({100*len(X_valid)/len(X):.1f}%)")
    return X_valid, y_valid


def time_series_cv(
    X: pd.DataFrame,
    y: np.ndarray,
    n_splits: int = 5
) -> List[Dict]:
    """时间序列交叉验证

    使用Walk-Forward Validation策略
    """
    feature_cols = get_feature_columns()
    X_array = X[feature_cols].values
    y_array = y

    tscv = TimeSeriesSplit(n_splits=n_splits)
    fold_results = []

    for fold_idx, (train_idx, val_idx) in enumerate(tscv.split(X_array)):
        X_train, X_val = X_array[train_idx], X_array[val_idx]
        y_train, y_val = y_array[train_idx], y_array[val_idx]

        # 标准化
        scaler = StandardScaler()
        X_train_scaled = scaler.fit_transform(X_train)
        X_val_scaled = scaler.transform(X_val)

        # LightGBM模型
        params = {
            'objective': 'regression',
            'metric': 'mae',
            'boosting_type': 'gbdt',
            'num_leaves': 31,
            'learning_rate': 0.05,
            'feature_fraction': 0.8,
            'bagging_fraction': 0.8,
            'bagging_freq': 5,
            'verbose': -1,
            'seed': 42,
        }

        train_data = lgb.Dataset(X_train_scaled, label=y_train)
        val_data = lgb.Dataset(X_val_scaled, label=y_val, reference=train_data)

        model = lgb.train(
            params,
            train_data,
            valid_sets=[train_data, val_data],
            valid_names=['train', 'val'],
            num_boost_round=500,
            callbacks=[lgb.early_stopping(50), lgb.log_evaluation(0)]
        )

        # 预测和评估
        y_pred = model.predict(X_val_scaled)

        mae = mean_absolute_error(y_val, y_pred)
        rmse = np.sqrt(mean_squared_error(y_val, y_pred))

        # MAPE (避免除以零)
        mask = y_val > 1
        if mask.sum() > 0:
            mape = np.mean(np.abs((y_val[mask] - y_pred[mask]) / y_val[mask])) * 100
        else:
            mape = np.nan

        fold_results.append({
            "fold": fold_idx + 1,
            "train_size": len(train_idx),
            "val_size": len(val_idx),
            "mae": mae,
            "rmse": rmse,
            "mape": mape,
        })

        logger.info(f"Fold {fold_idx + 1}: MAE={mae:.2f}, RMSE={rmse:.2f}, MAPE={mape:.2f}%")

    return fold_results


def train_final_model(X: pd.DataFrame, y: np.ndarray) -> Tuple[lgb.Booster, StandardScaler]:
    """训练最终模型（在全部数据上）"""
    feature_cols = get_feature_columns()
    X_array = X[feature_cols].values

    # 标准化
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X_array)

    params = {
        'objective': 'regression',
        'metric': 'mae',
        'boosting_type': 'gbdt',
        'num_leaves': 31,
        'learning_rate': 0.05,
        'feature_fraction': 0.8,
        'bagging_fraction': 0.8,
        'bagging_freq': 5,
        'verbose': -1,
        'seed': 42,
    }

    train_data = lgb.Dataset(X_scaled, label=y)

    # 使用合理的迭代次数
    final_model = lgb.train(
        params,
        train_data,
        num_boost_round=200,
    )

    logger.info("最终模型训练完成")

    return final_model, scaler


def evaluate_model(model: lgb.Booster, scaler: StandardScaler, X: pd.DataFrame, y: np.ndarray):
    """在验证集上评估模型"""
    feature_cols = get_feature_columns()
    X_array = X[feature_cols].values
    X_scaled = scaler.transform(X_array)

    y_pred = model.predict(X_scaled)

    mae = mean_absolute_error(y, y_pred)
    rmse = np.sqrt(mean_squared_error(y, y_pred))

    mask = y > 1
    if mask.sum() > 0:
        mape = np.mean(np.abs((y[mask] - y_pred[mask]) / y[mask])) * 100
    else:
        mape = np.nan

    logger.info(f"验证集评估: MAE={mae:.2f}, RMSE={rmse:.2f}, MAPE={mape:.2f}%")

    return {"mae": mae, "rmse": rmse, "mape": mape}


def save_model(model: lgb.Booster, scaler: StandardScaler, fold_results: List[Dict]):
    """保存模型和标准化器"""
    MODEL_DIR.mkdir(exist_ok=True)

    model_path = MODEL_DIR / "lightgbm_smp.pkl"
    scaler_path = MODEL_DIR / "scaler.pkl"

    with open(model_path, "wb") as f:
        pickle.dump(model, f)
    logger.info(f"模型已保存到: {model_path}")

    with open(scaler_path, "wb") as f:
        pickle.dump(scaler, f)
    logger.info(f"标准化器已保存到: {scaler_path}")


def save_evaluation_report(fold_results: List[Dict], final_metrics: Dict):
    """保存评估报告"""
    report = [
        "# 模型评估报告",
        "",
        f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "---",
        "",
        "## 交叉验证结果 (Walk-Forward)",
        "",
        "| Fold | Train Size | Val Size | MAE | RMSE | MAPE |",
        "|------|-----------|----------|-----|------|------|",
    ]

    for r in fold_results:
        report.append(f"| {r['fold']} | {r['train_size']} | {r['val_size']} | {r['mae']:.2f} | {r['rmse']:.2f} | {r['mape']:.2f}% |")

    # 计算平均值
    avg_mae = np.mean([r["mae"] for r in fold_results])
    avg_rmse = np.mean([r["rmse"] for r in fold_results])
    avg_mape = np.mean([r["mape"] for r in fold_results if not np.isnan(r["mape"])])

    report.extend([
        "",
        f"| **平均** | - | - | **{avg_mae:.2f}** | **{avg_rmse:.2f}** | **{avg_mape:.2f}%** |",
        "",
        "---",
        "",
        "## 最终模型验证集评估",
        "",
        f"- MAE: {final_metrics['mae']:.2f}",
        f"- RMSE: {final_metrics['rmse']:.2f}",
        f"- MAPE: {final_metrics['mape']:.2f}%",
        "",
    ])

    report_content = "\n".join(report)
    report_path = OUTPUT_DIR / "evaluation_report.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_content)

    logger.info(f"评估报告已保存到: {report_path}")


def main():
    """主函数"""
    logger.info("=" * 60)
    logger.info("Step 4: LightGBM模型训练")
    logger.info("=" * 60)

    # 加载数据
    X, y, metadata = load_features()

    # 过滤有效样本（有完整滞后特征）
    X_valid, y_valid = filter_valid_samples(X, y)

    if len(X_valid) < 100:
        logger.error("有效样本太少，无法训练")
        return

    # 时间序列交叉验证
    logger.info("\n开始时间序列交叉验证...")
    fold_results = time_series_cv(X_valid, y_valid, n_splits=5)

    # 训练最终模型
    logger.info("\n训练最终模型...")
    final_model, scaler = train_final_model(X_valid, y_valid)

    # 评估最终模型（在验证集上用最后20%数据）
    split_idx = int(len(X_valid) * 0.8)
    X_train_final = X_valid.iloc[:split_idx]
    y_train_final = y_valid[:split_idx]
    X_val_final = X_valid.iloc[split_idx:]
    y_val_final = y_valid[split_idx:]

    # 重新标准化
    scaler_final = StandardScaler()
    scaler_final.fit(X_train_final[get_feature_columns()].values)
    X_val_scaled = scaler_final.transform(X_val_final[get_feature_columns()].values)

    y_val_pred = final_model.predict(X_val_scaled)
    val_metrics = {
        "mae": mean_absolute_error(y_val_final, y_val_pred),
        "rmse": np.sqrt(mean_squared_error(y_val_final, y_val_pred)),
        "mape": np.mean(np.abs((y_val_final[y_val_final > 1] - y_val_pred[y_val_final > 1]) / y_val_final[y_val_final > 1])) * 100 if (y_val_final > 1).sum() > 0 else np.nan,
    }

    logger.info(f"\n最终验证集评估: MAE={val_metrics['mae']:.2f}, RMSE={val_metrics['rmse']:.2f}")

    # 保存模型
    save_model(final_model, scaler_final, fold_results)

    # 保存评估报告
    save_evaluation_report(fold_results, val_metrics)

    # 打印特征重要性
    logger.info("\n特征重要性:")
    importance = final_model.feature_importance()
    feature_names = get_feature_columns()
    for name, imp in sorted(zip(feature_names, importance), key=lambda x: -x[1]):
        logger.info(f"  {name}: {imp}")

    logger.info("\n" + "=" * 60)
    logger.info("训练完成!")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
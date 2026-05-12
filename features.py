"""
Step 3: 特征工程（简化版）
从配对数据中提取特征

注意：当前版本使用简化特征提取，因为特征文件的结构比较复杂。
后续可以改进以提取更多市场统计数据。
"""

import json
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

import pandas as pd
import numpy as np


# 配置
DATA_DIR = Path("F:/MyProjects/日前市场电价预测模型/historyData")
OUTPUT_DIR = Path("F:/MyProjects/日前市场电价预测模型")
MATCHED_PAIRS_FILE = OUTPUT_DIR / "matched_pairs.json"

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_matched_pairs() -> List[Dict]:
    """加载配对结果"""
    with open(MATCHED_PAIRS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def load_target_prices(filepath: Path) -> Optional[np.ndarray]:
    """加载目标文件中的96点SMP价格

    文件结构：
    - Row 0: 标题行，包含时间 (00:15, 00:30, ...)
    - Row 1: 系统边际价格，第1列是日期，第2-97列是96点价格
    - Row 2+: 其他机组价格
    """
    try:
        df = pd.read_excel(filepath, header=None)

        # 系统边际价格在Row 1
        smp_row_idx = 1

        # 提取96点价格（从第2列开始，共96列）
        prices = []
        for col_idx in range(2, min(98, df.shape[1])):
            val = df.iloc[smp_row_idx, col_idx]
            try:
                price = float(val)
                prices.append(price)
            except (ValueError, TypeError):
                prices.append(np.nan)

        prices = np.array(prices)
        if len(prices) != 96:
            logger.warning(f"价格点数不正确: {len(prices)}, 文件: {filepath.name}")
            return None

        # 检查是否有太多缺失值
        nan_count = np.isnan(prices).sum()
        if nan_count > 10:
            logger.warning(f"价格有太多缺失值: {nan_count}/96, 文件: {filepath.name}")
            return None

        return prices

    except Exception as e:
        logger.error(f"加载目标文件失败 {filepath.name}: {e}")
        return None


def extract_time_features(date_str: str, time_idx: int) -> Dict[str, float]:
    """提取时间特征

    Args:
        date_str: 日期字符串 "2026-01-05"
        time_idx: 时间点索引 (0-95)，0对应00:15，95对应23:45
    """
    dt = datetime.strptime(date_str, "%Y-%m-%d")
    hour = time_idx // 4
    minute = (time_idx % 4) * 15

    return {
        "hour": float(hour),
        "minute": float(minute),
        "day_of_week": float(dt.weekday()),
        "day_of_month": float(dt.day),
        "month": float(dt.month),
        "is_weekend": 1.0 if dt.weekday() >= 5 else 0.0,
        "quarter": float((dt.month - 1) // 3 + 1),
    }


def build_lag_features(
    date_to_prices: Dict[str, np.ndarray],
    target_date: str,
    time_idx: int
) -> Dict[str, float]:
    """构建滞后价格特征

    Args:
        date_to_prices: {日期: 96点价格数组}
        target_date: 目标日期
        time_idx: 时间点索引 (0-95)
    """
    dt = datetime.strptime(target_date, "%Y-%m-%d")
    lag_features = {}

    # t-24: 昨天同一时间点
    dt_t24 = dt - timedelta(days=1)
    date_t24 = dt_t24.strftime("%Y-%m-%d")
    if date_t24 in date_to_prices:
        lag_features["price_t-24"] = date_to_prices[date_t24][time_idx]
    else:
        lag_features["price_t-24"] = np.nan

    # t-48: 前天同一时间点
    dt_t48 = dt - timedelta(days=2)
    date_t48 = dt_t48.strftime("%Y-%m-%d")
    if date_t48 in date_to_prices:
        lag_features["price_t-48"] = date_to_prices[date_t48][time_idx]
    else:
        lag_features["price_t-48"] = np.nan

    # t-168: 上周同一时间点
    dt_t168 = dt - timedelta(days=7)
    date_t168 = dt_t168.strftime("%Y-%m-%d")
    if date_t168 in date_to_prices:
        lag_features["price_t-168"] = date_to_prices[date_t168][time_idx]
    else:
        lag_features["price_t-168"] = np.nan

    # t-1: 上一个时间点（滚动预测用）
    if time_idx > 0:
        lag_features["price_t-1"] = date_to_prices.get(target_date, np.array([]))[time_idx - 1] \
            if target_date in date_to_prices else np.nan
    else:
        lag_features["price_t-1"] = np.nan

    return lag_features


def prepare_dataset() -> Tuple[pd.DataFrame, np.ndarray, List[Dict]]:
    """准备训练数据集

    返回: (X, y, metadata)
    """
    matched_pairs = load_matched_pairs()
    logger.info(f"加载了 {len(matched_pairs)} 个配对")

    # 先加载所有价格数据
    date_to_prices = {}
    valid_pairs = []

    for pair in matched_pairs:
        date = pair["date"]
        target_file = pair["target_file"]
        prices = load_target_prices(Path(target_file))
        if prices is not None:
            date_to_prices[date] = prices
            valid_pairs.append(pair)

    logger.info(f"成功加载了 {len(date_to_prices)} 天的价格数据")

    if len(date_to_prices) == 0:
        logger.error("没有有效的价格数据")
        return pd.DataFrame(), np.array([]), []

    # 构建数据集
    X_list = []
    y_list = []
    metadata_list = []

    # 按日期排序
    sorted_dates = sorted(date_to_prices.keys())

    for pair in valid_pairs:
        date = pair["date"]
        prices = date_to_prices[date]

        # 为每个时间点构建特征
        for time_idx in range(96):
            # 时间特征
            time_feats = extract_time_features(date, time_idx)

            # 滞后价格特征
            lag_feats = build_lag_features(date_to_prices, date, time_idx)

            # 合并特征
            sample_features = {**time_feats, **lag_feats}

            X_list.append(sample_features)
            y_list.append(prices[time_idx])
            metadata_list.append({
                "date": date,
                "time_idx": time_idx,
                "hour": time_idx // 4,
                "minute": (time_idx % 4) * 15,
            })

    X = pd.DataFrame(X_list)
    y = np.array(y_list)

    logger.info(f"数据集: X.shape={X.shape}, y.shape={y.shape}")

    # 检查滞后特征的有效性
    lag_valid = X["price_t-24"].notna().sum()
    logger.info(f"有效滞后特征(t-24): {lag_valid}/{len(X)} ({100*lag_valid/len(X):.1f}%)")

    return X, y, metadata_list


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


def save_features(X: pd.DataFrame, y: np.ndarray, metadata: List[Dict]):
    """保存特征数据"""
    # 保存为CSV
    X_with_target = X.copy()
    X_with_target["target"] = y
    X_with_target.to_csv(OUTPUT_DIR / "features.csv", index=False, encoding="utf-8")
    logger.info(f"特征数据已保存到: {OUTPUT_DIR / 'features.csv'}")

    # 保存元数据
    with open(OUTPUT_DIR / "metadata.json", "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)
    logger.info(f"元数据已保存到: {OUTPUT_DIR / 'metadata.json'}")


def main():
    """主函数"""
    logger.info("=" * 60)
    logger.info("Step 3: 特征工程")
    logger.info("=" * 60)

    # 准备数据集
    X, y, metadata = prepare_dataset()

    if len(X) == 0:
        logger.error("没有数据，退出")
        return

    # 保存
    save_features(X, y, metadata)

    # 打印特征统计
    logger.info("=" * 60)
    logger.info("特征统计:")
    for col in X.columns:
        non_nan = X[col].notna().sum()
        logger.info(f"  {col}: mean={X[col].mean():.2f}, std={X[col].std():.2f}, valid={non_nan}/{len(X)}")
    logger.info("=" * 60)

    logger.info(f"\n目标变量统计:")
    logger.info(f"  mean={y.mean():.2f}, std={y.std():.2f}, min={y.min():.2f}, max={y.max():.2f}")

    return X, y, metadata


if __name__ == "__main__":
    main()
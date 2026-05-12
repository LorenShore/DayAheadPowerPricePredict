"""
Step 2: 数据匹配 Pipeline
建立目标文件与特征文件的日期匹配逻辑

产出:
- matched_pairs.json: 配对成功的文件列表
- unmatched_targets.json: 目标文件中无法匹配的
- unmatched_features.json: 特征文件中无法匹配的
- pipeline.log: 运行日志
"""

import os
import json
import re
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

import pandas as pd


# 配置
DATA_DIR = Path("F:/MyProjects/日前市场电价预测模型/historyData")
OUTPUT_DIR = Path("F:/MyProjects/日前市场电价预测模型")
LOG_FILE = OUTPUT_DIR / "pipeline.log"

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE, encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def parse_date_from_target_filename(filename: str) -> Optional[str]:
    """从目标文件名解析日期

    示例: 日前系统能量价格及机组节点价格0105.xlsx -> 2026-01-05
    """
    match = re.search(r'(\d{4})\.xlsx$', filename)
    if match:
        mmdd = match.group(1)
        month = int(mmdd[:2])
        day = int(mmdd[2:])
        # 文件日期实际上是2026年（根据文件内容中的日期）
        return f"2026-{month:02d}-{day:02d}"
    return None


def parse_date_from_feature_filename(filename: str) -> Optional[str]:
    """从特征文件名解析日期

    示例: 日前市场各类数据统计0105.xlsx -> 2026-01-05
    """
    match = re.search(r'(\d{4})\.xlsx$', filename)
    if match:
        mmdd = match.group(1)
        month = int(mmdd[:2])
        day = int(mmdd[2:])
        return f"2026-{month:02d}-{day:02d}"
    return None


def load_target_file(filepath: Path) -> Optional[Dict]:
    """加载目标文件，提取SMP价格数据

    返回: {
        "date": "2026-01-05",
        "smp_prices": [389, 365, 360, ...],  # 96点价格
        "unit_names": ["系统边际价格", "华能罗湾#5机组", ...]
    }
    """
    try:
        df = pd.read_excel(filepath, header=None)

        # 从文件内容中提取日期（第1列，第2行开始）
        date_str = None
        for row_idx in range(1, min(5, df.shape[0])):
            val = str(df.iloc[row_idx, 1]) if df.shape[1] > 1 else ""
            if "2026" in val or "2025" in val:
                try:
                    dt = pd.to_datetime(val)
                    date_str = dt.strftime("%Y-%m-%d")
                    break
                except:
                    continue

        if not date_str:
            # 尝试从文件名解析
            date_str = parse_date_from_target_filename(filepath.name)

        if not date_str:
            logger.warning(f"无法解析目标文件日期: {filepath.name}")
            return None

        # 查找"系统边际价格"所在的行
        smp_row_idx = None
        for row_idx in range(df.shape[0]):
            val = str(df.iloc[row_idx, 0])
            if "系统边际价格" in val or "系统边际" in val:
                smp_row_idx = row_idx
                break

        if smp_row_idx is None:
            logger.warning(f"目标文件中未找到'系统边际价格'行: {filepath.name}")
            return None

        # 提取96点价格（从第2列开始，共96列）
        smp_prices = []
        for col_idx in range(2, min(98, df.shape[1])):
            val = df.iloc[smp_row_idx, col_idx]
            try:
                price = float(val)
                smp_prices.append(price)
            except (ValueError, TypeError):
                # 跳过非数值
                pass

        if len(smp_prices) != 96:
            logger.warning(
                f"目标文件 {filepath.name} 的价格点数不正确: "
                f"期望96个，实际{len(smp_prices)}个"
            )

        # 提取所有机组名称（第0列）
        unit_names = []
        for row_idx in range(df.shape[0]):
            val = str(df.iloc[row_idx, 0])
            if val and val != "nan":
                unit_names.append(val)

        return {
            "date": date_str,
            "smp_prices": smp_prices,
            "unit_names": unit_names,
            "shape": df.shape
        }

    except Exception as e:
        logger.error(f"加载目标文件失败 {filepath.name}: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return None


def load_feature_file(filepath: Path) -> Optional[Dict]:
    """加载特征文件，提取市场统计数据

    返回: {
        "date_to_stats": {
            "2026-01-04": {"统调系统负荷预测": {...}, ...},
            "2026-01-05": {"统调系统负荷预测": {...}, ...}
        },
        "feature_names": ["统调系统负荷预测", ...]
    }
    """
    try:
        df = pd.read_excel(filepath, header=None)

        # 查找日期行（第0列包含日期的行）
        date_rows = {}
        for row_idx in range(df.shape[0]):
            val = str(df.iloc[row_idx, 0])
            if "2026" in val or "2025" in val:
                try:
                    dt = pd.to_datetime(val)
                    date_str = dt.strftime("%Y-%m-%d")
                    date_rows[date_str] = row_idx
                except:
                    continue

        if not date_rows:
            logger.warning(f"特征文件中未找到日期: {filepath.name}")
            return None

        # 特征名称在第0列，从第2行开始
        feature_names = []
        for row_idx in range(2, df.shape[0]):
            val = str(df.iloc[row_idx, 0])
            if val and val != "nan" and "2026" not in val:
                feature_names.append(val)

        # 为每个日期提取统计数据
        date_to_stats = {}
        for date_str, header_row in date_rows.items():
            stats = {}
            for col_idx in range(1, df.shape[1]):
                col_header_val = df.iloc[header_row, col_idx] if header_row < df.shape[0] else None
                if pd.isna(col_header_val):
                    continue

                # 这一列的统计数据
                row_offset = 1  # 最小值行在表头下1行
                if header_row + row_offset >= df.shape[0]:
                    continue

                min_val = df.iloc[header_row + row_offset, col_idx]
                max_val = df.iloc[header_row + row_offset + 1, col_idx] if header_row + row_offset + 1 < df.shape[0] else None
                avg_val = df.iloc[header_row + row_offset + 2, col_idx] if header_row + row_offset + 2 < df.shape[0] else None

                try:
                    stats[f"最小值"] = float(min_val) if not pd.isna(min_val) else None
                    stats[f"最大值"] = float(max_val) if not pd.isna(max_val) else None
                    stats[f"平均值"] = float(avg_val) if not pd.isna(avg_val) else None
                except (ValueError, TypeError):
                    pass

            date_to_stats[date_str] = stats

        return {
            "date_to_stats": date_to_stats,
            "feature_names": feature_names,
            "shape": df.shape
        }

    except Exception as e:
        logger.error(f"加载特征文件失败 {filepath.name}: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return None


def find_all_target_dates() -> Dict[str, Path]:
    """扫描所有目标文件，返回 {日期: 文件路径}"""
    target_files = list(DATA_DIR.glob("日前系统能量价格及机组节点价格*.xlsx"))
    date_to_file = {}

    for filepath in target_files:
        date_str = parse_date_from_target_filename(filepath.name)
        if date_str:
            date_to_file[date_str] = filepath
        else:
            logger.warning(f"无法从文件名解析日期: {filepath.name}")

    logger.info(f"找到 {len(date_to_file)} 个目标文件")
    return date_to_file


def find_all_feature_dates() -> Dict[str, List[Path]]:
    """扫描所有特征文件，返回 {日期: [文件路径列表]}"""
    feature_files = list(DATA_DIR.glob("日前市场各类数据统计*.xlsx"))
    date_to_files = {}

    for filepath in feature_files:
        date_str = parse_date_from_feature_filename(filepath.name)
        if date_str:
            if date_str not in date_to_files:
                date_to_files[date_str] = []
            date_to_files[date_str].append(filepath)
        else:
            logger.warning(f"无法从文件名解析日期: {filepath.name}")

    logger.info(f"找到 {len(date_to_files)} 个特征日期")
    return date_to_files


def match_data() -> Tuple[List[Dict], List[Dict], List[Dict]]:
    """匹配目标文件和特征文件

    返回: (matched_pairs, unmatched_targets, unmatched_features)
    """
    # 扫描文件
    target_date_to_file = find_all_target_dates()
    feature_date_to_files = find_all_feature_dates()

    matched_pairs = []
    unmatched_targets = []
    unmatched_features = []

    # 目标文件按日期匹配
    for date_str, target_path in target_date_to_file.items():
        if date_str in feature_date_to_files:
            # 找到匹配
            feature_paths = feature_date_to_files[date_str]
            matched_pairs.append({
                "date": date_str,
                "target_file": str(target_path),
                "feature_files": [str(p) for p in feature_paths]
            })
            logger.info(f"匹配成功: {date_str} -> 目标文件 + {len(feature_paths)}个特征文件")
        else:
            unmatched_targets.append({
                "date": date_str,
                "target_file": str(target_path),
                "reason": "未找到对应日期的特征文件"
            })
            logger.warning(f"目标文件无匹配: {date_str}")

    # 记录未匹配的特征文件
    matched_dates = set(p["date"] for p in matched_pairs)
    for date_str, feature_paths in feature_date_to_files.items():
        if date_str not in matched_dates:
            unmatched_features.append({
                "date": date_str,
                "feature_files": [str(p) for p in feature_paths],
                "reason": "未找到对应日期的目标文件"
            })
            logger.warning(f"特征文件无匹配: {date_str}")

    return matched_pairs, unmatched_targets, unmatched_features


def save_results(matched_pairs, unmatched_targets, unmatched_features):
    """保存匹配结果到JSON文件"""
    # 保存配对成功的结果
    matched_file = OUTPUT_DIR / "matched_pairs.json"
    with open(matched_file, "w", encoding="utf-8") as f:
        json.dump(matched_pairs, f, ensure_ascii=False, indent=2)
    logger.info(f"配对结果已保存到: {matched_file}")

    # 保存未匹配的目标文件
    unmatched_target_file = OUTPUT_DIR / "unmatched_targets.json"
    with open(unmatched_target_file, "w", encoding="utf-8") as f:
        json.dump(unmatched_targets, f, ensure_ascii=False, indent=2)
    logger.info(f"未匹配目标文件已保存到: {unmatched_target_file}")

    # 保存未匹配的特征文件
    unmatched_feature_file = OUTPUT_DIR / "unmatched_features.json"
    with open(unmatched_feature_file, "w", encoding="utf-8") as f:
        json.dump(unmatched_features, f, ensure_ascii=False, indent=2)
    logger.info(f"未匹配特征文件已保存到: {unmatched_feature_file}")


def main():
    """主函数"""
    logger.info("=" * 60)
    logger.info("Step 2: 数据匹配 Pipeline")
    logger.info("=" * 60)

    # 执行匹配
    matched_pairs, unmatched_targets, unmatched_features = match_data()

    # 保存结果
    save_results(matched_pairs, unmatched_targets, unmatched_features)

    # 统计摘要
    logger.info("=" * 60)
    logger.info("匹配摘要:")
    logger.info(f"  配对成功: {len(matched_pairs)} 对")
    logger.info(f"  未匹配目标文件: {len(unmatched_targets)} 个")
    logger.info(f"  未匹配特征文件: {len(unmatched_features)} 个")
    logger.info("=" * 60)

    # 打印日期范围
    if matched_pairs:
        dates = sorted([p["date"] for p in matched_pairs])
        logger.info(f"配对成功日期范围: {dates[0]} 到 {dates[-1]}")

    return matched_pairs, unmatched_targets, unmatched_features


if __name__ == "__main__":
    main()
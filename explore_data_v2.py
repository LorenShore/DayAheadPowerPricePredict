"""
深入探索数据结构 - 理解目标文件和特征文件的具体格式
"""

import pandas as pd
from pathlib import Path

DATA_DIR = Path("F:/MyProjects/日前市场电价预测模型/historyData")


def deep_explore_target():
    """深入分析目标文件"""
    filepath = DATA_DIR / "日前系统能量价格及机组节点价格0105.xlsx"

    print("=" * 80)
    print("深入分析目标文件")
    print("=" * 80)

    # 读取所有数据
    df = pd.read_excel(filepath, header=None)

    print(f"\n文件形状: {df.shape}")

    # 查看前几行
    print("\n--- 前5行所有列 ---")
    print(df.head(5).to_string())

    # 查看各列的数据类型
    print("\n--- 各列数据类型 ---")
    for col in range(min(10, df.shape[1])):
        sample = df.iloc[0, col]
        print(f"列{col}: type={type(sample)}, value={repr(sample)}")

    # 查找日期行
    print("\n--- 查找日期所在行 ---")
    for row in range(min(20, df.shape[0])):
        val = str(df.iloc[row, 1]) if df.shape[1] > 1 else ""
        if "2026" in val or "2025" in val:
            print(f"行{row}: 列1 = {val}")

    # 查看第0列
    print("\n--- 第0列内容 ---")
    print(df.iloc[:20, 0].to_string())

    # 查看数据区域
    print("\n--- 查看行10-20的数据结构 ---")
    print(df.iloc[10:20, :10].to_string())


def deep_explore_feature():
    """深入分析特征文件"""
    filepath = DATA_DIR / "日前市场各类数据统计0105.xlsx"

    print("\n" + "=" * 80)
    print("深入分析特征文件")
    print("=" * 80)

    # 读取所有数据
    df = pd.read_excel(filepath, header=None)

    print(f"\n文件形状: {df.shape}")

    # 查看所有内容
    print("\n--- 全部内容 ---")
    print(df.to_string())

    # 查看第一行（可能是列名）
    print("\n--- 第一行（可能是列名）---")
    for col in range(df.shape[1]):
        print(f"列{col}: {repr(df.iloc[0, col])}")


def explore_both_files():
    """同时探索目标文件和特征文件，找到配对方式"""
    target_file = DATA_DIR / "日前系统能量价格及机组节点价格0105.xlsx"
    feature_file = DATA_DIR / "日前市场各类数据统计0105.xlsx"

    print("\n" + "=" * 80)
    print("探索目标文件和特征文件的配对")
    print("=" * 80)

    target_df = pd.read_excel(target_file, header=None)
    feature_df = pd.read_excel(feature_file, header=None)

    print(f"\n目标文件: {target_file.name}, 形状: {target_df.shape}")
    print(f"特征文件: {feature_file.name}, 形状: {feature_df.shape}")

    # 从文件名提取日期
    import re
    match = re.search(r'(\d{4})\.xlsx$', target_file.name)
    if match:
        mmdd = match.group(1)
        month = int(mmdd[:2])
        day = int(mmdd[2:])
        print(f"目标文件名日期: 2026-{month:02d}-{day:02d}")

    match = re.search(r'(\d{4})\.xlsx$', feature_file.name)
    if match:
        mmdd = match.group(1)
        month = int(mmdd[:2])
        day = int(mmdd[2:])
        print(f"特征文件名日期: 2026-{month:02d}-{day:02d}")

    # 查找目标文件中的日期
    print("\n--- 目标文件中的日期 ---")
    for row in range(min(50, target_df.shape[0])):
        for col in range(min(5, target_df.shape[1])):
            val = str(target_df.iloc[row, col])
            if "2026" in val and ":" not in val:
                print(f"行{row}, 列{col}: {val}")

    # 查找特征文件中的日期
    print("\n--- 特征文件中的日期 ---")
    for row in range(min(50, feature_df.shape[0])):
        for col in range(min(5, feature_df.shape[1])):
            val = str(feature_df.iloc[row, col])
            if "2026" in val and ":" not in val:
                print(f"行{row}, 列{col}: {val}")


if __name__ == "__main__":
    deep_explore_target()
    deep_explore_feature()
    explore_both_files()
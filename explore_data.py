"""
Step 1: 数据探索脚本
探索Excel文件结构，确认日期列位置和96点价格格式

产出: exploration_report.md
"""

import os
import json
from pathlib import Path

import pandas as pd


# 数据目录
DATA_DIR = Path("F:/MyProjects/日前市场电价预测模型/historyData")

# 报告输出路径
REPORT_PATH = Path("F:/MyProjects/日前市场电价预测模型/exploration_report.md")


def find_files():
    """扫描数据目录，找到目标文件和特征文件"""
    target_files = list(DATA_DIR.glob("日前系统能量价格及机组节点价格*.xlsx"))
    feature_files = list(DATA_DIR.glob("日前市场各类数据统计*.xlsx"))

    print(f"找到目标文件: {len(target_files)} 个")
    print(f"找到特征文件: {len(feature_files)} 个")

    return target_files, feature_files


def parse_date_from_filename(filename):
    """从文件名解析日期，示例：日前系统能量价格及机组节点价格0105.xlsx -> 2025-01-05"""
    import re

    # 提取4位日期数字 (MMDD)
    match = re.search(r'(\d{4})\.xlsx$', filename.name)
    if match:
        mmdd = match.group(1)
        month = int(mmdd[:2])
        day = int(mmdd[2:])
        # 假设年份为2025年
        return f"2025-{month:02d}-{day:02d}"
    return None


def explore_target_file(filepath):
    """探索目标文件结构"""
    print(f"\n{'='*60}")
    print(f"探索目标文件: {filepath.name}")

    try:
        # 读取Excel文件
        df = pd.read_excel(filepath, header=None)

        print(f"\n文件形状: {df.shape} (行数, 列数)")
        print(f"\n前20行数据:")

        # 打印前20行，前10列
        pd.set_option('display.max_columns', 10)
        pd.set_option('display.width', 200)
        print(df.head(20).to_string())

        # 查找日期相关列
        print(f"\n查找日期列...")
        date_col_idx = None
        date_col_value = None

        for col_idx in range(min(10, df.shape[1])):
            col_values = df.iloc[:, col_idx].astype(str)
            # 查找包含日期格式的列
            for row_idx in range(min(10, df.shape[0])):
                val = str(df.iloc[row_idx, col_idx])
                if any(char in val for char in ['2025', '2024', '/', '-']) and any(c.isdigit() for c in val):
                    print(f"  列{col_idx}, 行{row_idx}: {val}")
                    date_col_idx = col_idx
                    date_col_value = val
                    break
            if date_col_idx is not None:
                break

        # 查找96点价格数据的位置
        print(f"\n分析96点价格数据位置...")
        price_data_info = {
            "possible_rows": [],
            "possible_cols": [],
        }

        # 假设96点价格在某个数据区域，检查数值范围
        for row_idx in range(min(30, df.shape[0])):
            row_data = df.iloc[row_idx, :]
            numeric_count = pd.to_numeric(row_data, errors='coerce').notna().sum()
            if numeric_count > 50:  # 大量数值
                sample_values = row_data[pd.to_numeric(row_data, errors='coerce').notna()].head(5)
                print(f"  行{row_idx}: {numeric_count} 个数值, 示例值: {list(sample_values)}")

        return {
            "filename": filepath.name,
            "shape": df.shape,
            "date_col_idx": date_col_idx,
            "date_col_value": date_col_value,
            "parsed_date": parse_date_from_filename(filepath),
        }

    except Exception as e:
        print(f"  错误: {e}")
        import traceback
        traceback.print_exc()
        return {"filename": filepath.name, "error": str(e)}


def explore_feature_file(filepath):
    """探索特征文件结构"""
    print(f"\n{'='*60}")
    print(f"探索特征文件: {filepath.name}")

    try:
        # 读取Excel文件
        df = pd.read_excel(filepath, header=None)

        print(f"\n文件形状: {df.shape} (行数, 列数)")
        print(f"\n前10行数据:")

        # 打印前10行
        pd.set_option('display.max_columns', 10)
        pd.set_option('display.width', 200)
        print(df.head(10).to_string())

        # 查找日期相关列
        print(f"\n查找日期列...")
        date_col_idx = None
        date_col_value = None

        for col_idx in range(min(10, df.shape[1])):
            for row_idx in range(min(10, df.shape[0])):
                val = str(df.iloc[row_idx, col_idx])
                if any(char in val for char in ['2025', '2024', '/', '-']) and any(c.isdigit() for c in val):
                    print(f"  列{col_idx}, 行{row_idx}: {val}")
                    date_col_idx = col_idx
                    date_col_value = val
                    break
            if date_col_idx is not None:
                break

        # 打印列名（假设第一行是列名）
        print(f"\n假设第一行为列名，检查数值范围...")
        first_row = df.iloc[0, :]
        print(f"第一行内容（前10列）: {list(first_row.head(10))}")

        # 统计数值列
        numeric_stats = {}
        for col_idx in range(min(30, df.shape[1])):
            col_data = pd.to_numeric(df.iloc[1:, col_idx], errors='coerce')
            valid_data = col_data.dropna()
            if len(valid_data) > 10:
                numeric_stats[df.iloc[0, col_idx]] = {
                    "min": float(valid_data.min()),
                    "max": float(valid_data.max()),
                    "mean": float(valid_data.mean()),
                    "count": int(len(valid_data)),
                }

        print(f"\n数值列统计（前20列）:")
        for col_name, stats in list(numeric_stats.items())[:20]:
            print(f"  {col_name}: min={stats['min']:.2f}, max={stats['max']:.2f}, mean={stats['mean']:.2f}")

        return {
            "filename": filepath.name,
            "shape": df.shape,
            "date_col_idx": date_col_idx,
            "date_col_value": date_col_value,
            "parsed_date": parse_date_from_filename(filepath),
            "numeric_stats": numeric_stats,
        }

    except Exception as e:
        print(f"  错误: {e}")
        import traceback
        traceback.print_exc()
        return {"filename": filepath.name, "error": str(e)}


def generate_report(target_results, feature_results):
    """生成探索报告"""

    report_lines = [
        "# 数据探索报告",
        "",
        "生成时间: 2026-05-12",
        "",
        "---",
        "",
        "## 目标文件分析",
        "",
    ]

    for result in target_results:
        report_lines.append(f"### {result.get('filename', 'unknown')}")
        report_lines.append("")
        if "error" in result:
            report_lines.append(f"**错误**: {result['error']}")
        else:
            report_lines.append(f"- 文件形状: {result.get('shape')}")
            report_lines.append(f"- 解析日期（从文件名）: {result.get('parsed_date')}")
            report_lines.append(f"- 日期列位置: 列 {result.get('date_col_idx')}")
            report_lines.append(f"- 日期列示例值: {result.get('date_col_value')}")
        report_lines.append("")

    report_lines.extend([
        "---",
        "",
        "## 特征文件分析",
        "",
    ])

    for result in feature_results:
        report_lines.append(f"### {result.get('filename', 'unknown')}")
        report_lines.append("")
        if "error" in result:
            report_lines.append(f"**错误**: {result['error']}")
        else:
            report_lines.append(f"- 文件形状: {result.get('shape')}")
            report_lines.append(f"- 解析日期（从文件名）: {result.get('parsed_date')}")
            report_lines.append(f"- 日期列位置: 列 {result.get('date_col_idx')}")
            report_lines.append(f"- 日期列示例值: {result.get('date_col_value')}")

            # 添加数值统计
            stats = result.get('numeric_stats', {})
            if stats:
                report_lines.append("")
                report_lines.append("**数值特征统计:**")
                for col_name, col_stats in list(stats.items())[:10]:
                    report_lines.append(
                        f"- {col_name}: min={col_stats['min']:.2f}, "
                        f"max={col_stats['max']:.2f}, mean={col_stats['mean']:.2f}"
                    )
        report_lines.append("")

    report_lines.extend([
        "---",
        "",
        "## 关键发现",
        "",
        "- [TODO] 日期列的具体位置和格式",
        "- [TODO] 96点价格数据的行列位置",
        "- [TODO] 特征字段的名称和数值范围",
        "- [TODO] 目标文件与特征文件的配对情况",
        "",
    ])

    report_content = "\n".join(report_lines)

    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write(report_content)

    print(f"\n{'='*60}")
    print(f"报告已保存到: {REPORT_PATH}")
    print(f"报告长度: {len(report_content)} 字符")

    return report_content


def main():
    """主函数"""
    print("=" * 60)
    print("Step 1: 数据探索")
    print("=" * 60)

    # 扫描文件
    target_files, feature_files = find_files()

    if not target_files:
        print("错误: 未找到目标文件")
        return

    if not feature_files:
        print("错误: 未找到特征文件")
        return

    # 选择代表性文件进行探索（取前3个）
    sample_targets = sorted(target_files)[:3]
    sample_features = sorted(feature_files)[:3]

    print(f"\n选择目标文件: {[f.name for f in sample_targets]}")
    print(f"选择特征文件: {[f.name for f in sample_features]}")

    # 探索目标文件
    target_results = []
    for filepath in sample_targets:
        result = explore_target_file(filepath)
        target_results.append(result)

    # 探索特征文件
    feature_results = []
    for filepath in sample_features:
        result = explore_feature_file(filepath)
        feature_results.append(result)

    # 生成报告
    report = generate_report(target_results, feature_results)

    print("\n" + "=" * 60)
    print("探索完成！")
    print("=" * 60)


if __name__ == "__main__":
    main()
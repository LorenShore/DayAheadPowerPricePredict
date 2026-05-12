# 实现计划：日前电力市场价格预测系统

生成时间：2026-05-12
分支：unknown
设计文档：`F:/MyProjects/日前市场电价预测模型/design.md`

---

## Step 0: 范围确认

### 核心目标
- 构建日前电价预测系统（预测次日96点SMP）
- 使用LightGBM单一模型
- 数据管道优先（解决91个目标文件与359个特征文件的匹配问题）
- 最终交付Web界面给调度员

### 复杂度检查
- 文件数：不超过8个新Python模块
- 新增服务：2个（数据处理服务、预测服务）
- 架构：简单，不算复杂

### 现有代码
- 无。空目录，只有design.md

---

## 实现步骤

### Step 1: 数据探索脚本
**目的**：理解Excel文件结构，确认日期列位置和96点价格格式

**产出**：`explore_data.py`

```
historyData/
├── 日前系统能量价格及机组节点价格*.xlsx  (91个目标文件)
├── 日前市场各类数据统计*.xlsx             (359个特征文件)
└── 日前市场出清数据统计*.xlsx             (少量额外数据)
```

**任务**：
1. 读取3-5个代表性目标文件，打印：
   - 所有列名
   - 日期列位置和格式
   - 96点价格在哪（行/列）
   - 数据样例（前3行）

2. 读取3-5个代表性特征文件，打印：
   - 所有列名
   - 日期列位置和格式
   - 各特征字段数值范围

**输出**：`exploration_report.md`（记录发现的数据结构）

---

### Step 2: 数据匹配pipeline
**目的**：建立目标文件与特征文件的日期匹配逻辑

**产出**：`data_pipeline.py`

**核心逻辑**：
```python
# 伪代码
def load_matched_data(target_dir, feature_dir):
    # 1. 扫描所有目标文件，提取日期
    # 2. 扫描所有特征文件，提取日期
    # 3. 按日期匹配（YYYY-MM-DD格式）
    # 4. 输出配对成功的样本列表

    # 配对成功 → (target_file, feature_file, date)
    # 配对失败 → 单独记录，方便后续排查
```

**日期匹配规则**：
- 目标文件名示例：`日前系统能量价格及机组节点价格0105.xlsx` → 日期 2025-01-05
- 特征文件名示例：`日前市场各类数据统计0105.xlsx` → 日期 2025-01-05
- 文件内容中的日期列也需要解析

**错误处理和验证（问题1修复）**：
- 日期解析try/except，捕获格式不统一的日期
- 文件存在性检查
- 空文件跳过 + 日志记录（logging模块）
- 字符编码处理（UTF-8/GBK自动检测）
- 验证日期范围，过滤不合理日期

**配对数量不足时的应急方案**：
- 如果配对数量 < 30，在 `exploration_report.md` 中明确标注
- 方案A：降低特征维度，只用3-4个核心特征（历史SMP滞后、统调负荷、风电/光伏）
- 方案B：使用合成数据 Demo 验证流程，但标注"模型不可用于实际预测"
- 方案C：扩充数据源，联系数据团队补齐缺失文件
- 优先选择方案A（数据稀缺时简化模型比合成数据更可靠）

**输出**：
- `matched_pairs.json`：配对成功的文件列表
- `unmatched_targets.json`：目标文件中无法匹配的
- `unmatched_features.json`：特征文件中无法匹配的
- `pipeline.log`：运行日志

---

### Step 3: 特征工程
**目的**：从配对数据中提取特征

**产出**：`features.py`

**特征定义**：
```python
FEATURE_COLUMNS = [
    # 负荷预测（3个）
    '统调系统负荷预测',
    '非统调系统负荷预测',
    '调度系统负荷预测',

    # 外来电力
    '受华东电力',

    # 发电类型出力（7个）
    '固定出力总加',
    '燃机非供热出力',
    '供热综合利用',
    '自备电厂出力',
    '抽水蓄能出力',
    '燃气电厂出力',

    # 再生能源（2个）
    '风电出力',
    '光伏出力',

    # 储能
    '储能出力',

    # 机组统计（每个有min/max/avg）
    '参与市场机组发电总加_min',
    '参与市场机组发电总加_max',
    '参与市场机组发电总加_avg',
]

# 滞后价格特征
LAG_FEATURES = ['price_t-24', 'price_t-48', 'price_t-168']  # 昨天、同小时前天、同小时上周

# 时间特征
TIME_FEATURES = ['hour', 'day_of_week', 'month']
```

**目标变量**：
- `SMP`：系统能量价格，96点/天

---

### Step 4: LightGBM模型训练
**目的**：训练单一LightGBM模型预测96点价格

**产出**：`train.py` + `models/`目录

**模型配置**：
```python
model_config = {
    'objective': 'regression',
    'metric': 'mae',
    'boosting_type': 'gbdt',
    'num_leaves': 31,
    'learning_rate': 0.05,
    'feature_fraction': 0.8,
    'bagging_fraction': 0.8,
    'bagging_freq': 5,
    'verbose': -1,
}
```

**时间序列交叉验证策略（问题2修复）**：
- 使用滚动窗口验证（Walk-Forward Validation）
- 每次用前N天训练，预测下1天
- 例如：N=7，前7天训练，预测第8天；然后滚动

**滞后特征数据泄漏问题处理**：
- 交叉验证时，验证集样本必须保证其滞后特征（t-24, t-48, t-168）在训练集中有真实值
- 例如：验证第8天时，t-24需要第7天的真实价格，这个价格会在训练集里
- 数据配对时记录可用滞后天数，只用有完整滞后历史的样本
- 验证集是连续的最后30天（但需要确保这30天之前的7天都有真实价格数据）

**交叉验证实现**：
```python
from sklearn.model_selection import TimeSeriesSplit

# 过滤掉滞后特征不完整的样本
valid_indices = [i for i in range(len(X)) if i >= 7]  # 需要t-168的滞后

tscv = TimeSeriesSplit(n_splits=5)
for train_idx, val_idx in tscv.split(valid_indices):
    actual_train = [valid_indices[i] for i in train_idx]
    actual_val = [valid_indices[i] for i in val_idx]
    # 确保val_idx的样本其滞后特征都在train_idx里
```

**训练流程**：
1. 加载配对数据
2. 时间序列交叉验证（5-fold滚动窗口）
3. 特征标准化（StandardScaler）
4. 训练LightGBM
5. 评估（MAE、RMSE、MAPE）
6. 保存模型到`models/lightgbm_smp.pkl`

**输出**：
- `models/lightgbm_smp.pkl`：训练好的模型
- `models/scaler.pkl`：特征标准化器
- `evaluation_report.md`：模型评估结果（包含各fold的MAE）

---

### Step 5: 预测服务API
**目的**：提供REST API供前端调用

**产出**：`api.py`（FastAPI）

**端点**：

```
POST /predict
  输入：次日特征数据（负荷、再生能源预测等）
  输出：96点价格预测

GET /health
  输出：服务健康状态

GET /model_info
  输出：模型版本、训练日期、特征数量
```

**请求格式（Pydantic模型验证，问题3修复）**：
```python
from pydantic import BaseModel, Field
from typing import Optional

class FeatureInput(BaseModel):
    """预测请求的输入特征验证模型"""
    # 必填字段（必须为非负数）
    统调系统负荷预测: float = Field(..., ge=0, description="单位：MW")
    非统调系统负荷预测: float = Field(..., ge=0)
    调度系统负荷预测: float = Field(..., ge=0)
    受华东电力: float = Field(..., ge=0)

    # 再生能源
    风电出力: float = Field(..., ge=0)
    光伏出力: float = Field(..., ge=0)

    # 可选字段有默认值
    储能出力: Optional[float] = Field(0, ge=0)
    固定出力总加: Optional[float] = Field(0, ge=0)
    燃机非供热出力: Optional[float] = Field(0, ge=0)
    供热综合利用: Optional[float] = Field(0, ge=0)
    自备电厂出力: Optional[float] = Field(0, ge=0)
    抽水蓄能出力: Optional[float] = Field(0, ge=0)
    燃气电厂出力: Optional[float] = Field(0, ge=0)

    class Config:
        json_schema_extra = {
            "example": {
                "统调系统负荷预测": 15000,
                "非统调系统负荷预测": 3000,
                "调度系统负荷预测": 18000,
                "受华东电力": 2000,
                "风电出力": 500,
                "光伏出力": 300
            }
        }
```

**响应格式**：
```json
{
  "success": true,
  "date": "2025-02-01",
  "predictions": [
    {"time": "00:00", "price": 350.5},
    {"time": "00:15", "price": 348.2},
    ... 共96个点
  ],
  "metadata": {
    "model_version": "1.0.0",
    "features_used": 24
  }
}
```

---

### Step 6: Web前端
**目的**：调度员界面

**产出**：`frontend/`目录（React + ECharts）

**页面**：

1. **预测页面**（首页）
   - 输入次日特征（表单）
   - 显示96点价格曲线
   - 显示统计值（均值、最高、最低）

2. **历史对比页面**
   - 选择历史日期
   - 显示预测 vs 实际对比
   - 误差指标（MAE、RMSE）

3. **敏感性分析页面**
   - 拖动滑块调整风电/光伏/负荷
   - 实时显示价格变化
   - SHAP特征重要性图

**敏感性分析实现方案（问题4修复）**：
- 训练完成后，计算所有特征的SHAP值并缓存到`models/shap_values.json`
- 同时计算部分依赖图（PDP）保存到`models/pdp_values.json`
- 前端滑块调整时，使用PDP进行单特征敏感性展示
- 多特征交互时，显示各特征的SHAP重要性排序

```
训练阶段：
  train.py → 计算SHAP值 → 保存到 models/shap_values.json
  train.py → 计算PDP曲线 → 保存到 models/pdp_values.json

预测阶段（API）：
  收到单特征调整 → 加载PDP → 返回该特征的影响
  收到多特征调整 → 加载SHAP排序 → 返回特征重要性

前端：
  滑块拖动 → 请求 /sensitivity_predict → 使用PDP快速响应（<100ms）
  显示特征重要性 → 使用预计算SHAP排序
```

**说明**：SHAP值反映单个特征对单个预测的贡献，无法线性插值。PDP显示单一特征变化对平均预测的影响，可用于滑块交互。多特征同时调整时只展示特征重要性排序。

**技术栈**：
- React 18
- ECharts（图表）
- TailwindCSS（样式）
- Vite（构建）

---

## 文件结构

```
F:/MyProjects/日前市场电价预测模型/
├── design.md                    # 设计文档
├── plan.md                      # 本计划
├── exploration_report.md         # Step 1产出
├── explore_data.py              # Step 1
├── data_pipeline.py             # Step 2
├── features.py                  # Step 3
├── train.py                     # Step 4
├── models/
│   ├── lightgbm_smp.pkl
│   └── scaler.pkl
├── api.py                       # Step 5
├── frontend/                   # Step 6
│   ├── package.json
│   ├── src/
│   │   ├── App.jsx
│   │   ├── pages/
│   │   │   ├── PredictPage.jsx
│   │   │   ├── HistoryPage.jsx
│   │   │   └── SensitivityPage.jsx
│   │   └── components/
│   │       ├── PriceChart.jsx
│   │       └── FeatureSlider.jsx
│   └── vite.config.js
├── requirements.txt
└── README.md
```

---

## NOT in scope

1. **epftoolbox集成** — 设计文档提到，但当前版本用LightGBM自己实现，epftoolbox留作后续研究
2. **实时预测更新** — 当前是批处理模式，调度员手动触发
3. **用户认证** — 第一版不包含，后续需要时再加
4. **Docker部署** — 本地运行足够，生产环境后续考虑

---

## What already exists

- `design.md`：已批准的设计文档
- `historyData/`：数据目录（91个目标文件 + 359个特征文件）

---

## 依赖

```
pandas
openpyxl
lightgbm
scikit-learn
fastapi
uvicorn
react
echarts
vite
tailwindcss
```

---

## 执行顺序

```
Step 1 → Step 2 → Step 3 → Step 4 → Step 5 → Step 6
  ↑         ↑         ↑         ↑
  |         |         |         └── 必须在上一步之后
  |         |         └── Step 2完成后开始
  |         └── Step 1确认数据结构后开始
  └── 从这里开始
```

---

## Step 1 详细任务

`explore_data.py` 需要：

1. 读取目标文件：
   - `日前系统能量价格及机组节点价格0105.xlsx`
   - `日前系统能量价格及机组节点价格0110.xlsx`
   - `日前系统能量价格及机组节点价格0115.xlsx`

2. 对每个文件：
   - `df.columns` → 打印所有列名
   - 查找日期列（可能是"日期"、"date"、"日期列"等）
   - 打印前5行看数据格式
   - 识别96点价格在哪些列

3. 读取特征文件：
   - `日前市场各类数据统计0105.xlsx`
   - `日前市场各类数据统计0110.xlsx`
   - `日前市场各类数据统计0115.xlsx`

4. 对每个文件：
   - `df.columns` → 打印所有列名
   - 查找日期列
   - 打印前5行看数据格式

5. 输出到`exploration_report.md`

---

## 开始实施

**下一步**：运行Step 1，执行`explore_data.py`探索数据结构

确认：你能运行Python脚本吗？是否需要我帮你写`explore_data.py`并执行？
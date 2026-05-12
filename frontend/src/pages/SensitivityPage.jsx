import React, { useState } from 'react'
import ReactECharts from 'echarts-for-react'

const FEATURE_OPTIONS = [
  { value: 'hour', label: '小时 (hour)' },
  { value: 'minute', label: '分钟 (minute)' },
  { value: 'day_of_week', label: '星期 (day_of_week)' },
  { value: 'day_of_month', label: '日期 (day_of_month)' },
  { value: 'month', label: '月份 (month)' },
  { value: 'is_weekend', label: '是否周末 (is_weekend)' },
  { value: 'quarter', label: '季度 (quarter)' },
  { value: 'price_t-24', label: '24小时前价格 (price_t-24)' },
  { value: 'price_t-48', label: '48小时前价格 (price_t-48)' },
  { value: 'price_t-168', label: '168小时前价格 (price_t-168)' },
  { value: 'price_t-1', label: '1小时前价格 (price_t-1)' },
]

function SensitivityPage() {
  const [selectedFeature, setSelectedFeature] = useState('hour')
  const [sensitivityData, setSensitivityData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const handleFeatureChange = async (feature) => {
    setSelectedFeature(feature)
    setLoading(true)
    setError(null)

    try {
      const response = await fetch('/api/sensitivity', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ feature }),
      })

      if (!response.ok) {
        throw new Error('获取敏感性数据失败')
      }

      const data = await response.json()
      setSensitivityData(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const getChartOption = () => {
    if (!sensitivityData || !sensitivityData.data) return {}

    const featureName = FEATURE_OPTIONS.find(f => f.value === sensitivityData.feature)?.label || sensitivityData.feature

    return {
      title: {
        text: `${featureName} 偏依赖分析`,
      },
      tooltip: {
        trigger: 'axis',
        formatter: (params) => {
          const point = params[0]
          return `${point.name}: ${point.value.toFixed(2)} 元/MWh`
        },
      },
      xAxis: {
        type: 'category',
        data: sensitivityData.data.map(d => d.feature_value.toString()),
        name: sensitivityData.feature,
        axisLabel: {
          rotate: 45,
        },
      },
      yAxis: {
        type: 'value',
        name: '偏依赖值',
      },
      series: [
        {
          name: '偏依赖',
          type: 'line',
          data: sensitivityData.data.map(d => d.partial_dependence.toFixed(2)),
          smooth: true,
          areaStyle: {
            color: 'rgba(139, 92, 246, 0.2)',
          },
          lineStyle: {
            color: '#8b5cf6',
            width: 2,
          },
          itemStyle: {
            color: '#8b5cf6',
          },
        },
      ],
      dataZoom: [
        {
          type: 'inside',
          start: 0,
          end: 100,
        },
      ],
    }
  }

  const getFeatureDescription = (feature) => {
    const descriptions = {
      'hour': '反映日内电价周期模式，如高峰/低谷时段',
      'minute': '反映15分钟粒度的价格变化',
      'day_of_week': '反映周内工作日/休息日差异',
      'day_of_month': '反映月内账单周期对价格的影响',
      'month': '反映季节性电价变化',
      'is_weekend': '周末与工作日的价格差异',
      'quarter': '反映季度性供需变化',
      'price_t-24': '前一天同期价格，重要的短期预测因子',
      'price_t-48': '两天前同期价格，反映中期趋势',
      'price_t-168': '一周前同期价格，反映周周期性',
      'price_t-1': '上一个时间点的价格，反映连续性',
    }
    return descriptions[feature] || ''
  }

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-lg shadow p-6">
        <h2 className="text-xl font-semibold mb-4">敏感性分析</h2>
        <p className="text-gray-600 mb-4">
          通过偏依赖分析 (Partial Dependence Plot) 展示各特征对价格预测的影响程度。
        </p>

        <div className="mb-6">
          <label className="block text-sm font-medium text-gray-700 mb-2">
            选择分析特征
          </label>
          <div className="grid grid-cols-3 gap-3">
            {FEATURE_OPTIONS.map(option => (
              <button
                key={option.value}
                onClick={() => handleFeatureChange(option.value)}
                className={`px-4 py-2 rounded-md text-sm font-medium transition-colors ${
                  selectedFeature === option.value
                    ? 'bg-purple-600 text-white'
                    : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
                }`}
              >
                {option.label}
              </button>
            ))}
          </div>
        </div>

        {error && (
          <div className="mt-4 p-4 bg-red-100 text-red-700 rounded-md">
            {error}
          </div>
        )}
      </div>

      {loading && (
        <div className="bg-white rounded-lg shadow p-6">
          <div className="flex items-center justify-center h-64">
            <div className="text-gray-500">加载中...</div>
          </div>
        </div>
      )}

      {sensitivityData && !loading && (
        <>
          <div className="bg-white rounded-lg shadow p-6">
            <h3 className="text-lg font-semibold mb-2">
              {FEATURE_OPTIONS.find(f => f.value === sensitivityData.feature)?.label}
            </h3>
            <p className="text-gray-600 mb-4">
              {getFeatureDescription(sensitivityData.feature)}
            </p>
            <ReactECharts option={getChartOption()} style={{ height: '400px' }} />
          </div>

          <div className="bg-white rounded-lg shadow p-6">
            <h3 className="text-lg font-semibold mb-4">数据点详情</h3>
            <div className="overflow-auto max-h-64">
              <table className="min-w-full divide-y divide-gray-200">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-4 py-2 text-left text-sm font-medium text-gray-500">
                      {sensitivityData.feature}
                    </th>
                    <th className="px-4 py-2 text-right text-sm font-medium text-gray-500">
                      偏依赖值
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200">
                  {sensitivityData.data.map((point, idx) => (
                    <tr key={idx} className={idx % 2 === 0 ? 'bg-white' : 'bg-gray-50'}>
                      <td className="px-4 py-2 text-sm text-gray-900">
                        {point.feature_value.toFixed(2)}
                      </td>
                      <td className="px-4 py-2 text-sm text-right text-gray-900">
                        {point.partial_dependence.toFixed(2)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}

      {!sensitivityData && !loading && (
        <div className="bg-white rounded-lg shadow p-6">
          <div className="text-center text-gray-500 py-8">
            选择上方特征开始分析
          </div>
        </div>
      )}
    </div>
  )
}

export default SensitivityPage
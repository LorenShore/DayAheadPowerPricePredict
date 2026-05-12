import React, { useState } from 'react'
import ReactECharts from 'echarts-for-react'

function PredictPage() {
  const [formData, setFormData] = useState({
    date: new Date().toISOString().split('T')[0],
    price_t_24: '',
    price_t_48: '',
    price_t_168: '',
  })
  const [predictions, setPredictions] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const handleInputChange = (e) => {
    const { name, value } = e.target
    setFormData(prev => ({ ...prev, [name]: value }))
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setLoading(true)
    setError(null)

    try {
      const response = await fetch('/api/predict', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          date: formData.date,
          price_t_24: formData.price_t_24 ? parseFloat(formData.price_t_24) : null,
          price_t_48: formData.price_t_48 ? parseFloat(formData.price_t_48) : null,
          price_t_168: formData.price_t_168 ? parseFloat(formData.price_t_168) : null,
        }),
      })

      if (!response.ok) {
        throw new Error('预测请求失败')
      }

      const data = await response.json()
      setPredictions(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const getChartOption = () => {
    if (!predictions) return {}

    const times = predictions.predictions.map(p => p.time)
    const prices = predictions.predictions.map(p => p.price)

    return {
      title: {
        text: `${predictions.date} 日前电价预测`,
      },
      tooltip: {
        trigger: 'axis',
      },
      xAxis: {
        type: 'category',
        data: times,
        name: '时间',
      },
      yAxis: {
        type: 'value',
        name: '价格 (元/MWh)',
      },
      series: [
        {
          name: '预测价格',
          type: 'line',
          data: prices,
          smooth: true,
          areaStyle: {
            color: 'rgba(59, 130, 246, 0.2)',
          },
          lineStyle: {
            color: '#3b82f6',
            width: 2,
          },
          itemStyle: {
            color: '#3b82f6',
          },
        },
      ],
    }
  }

  const stats = predictions ? {
    mean: (predictions.predictions.reduce((sum, p) => sum + p.price, 0) / predictions.predictions.length).toFixed(2),
    max: Math.max(...predictions.predictions.map(p => p.price)).toFixed(2),
    min: Math.min(...predictions.predictions.map(p => p.price)).toFixed(2),
  } : null

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-lg shadow p-6">
        <h2 className="text-xl font-semibold mb-4">输入预测参数</h2>
        <form onSubmit={handleSubmit} className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              预测日期
            </label>
            <input
              type="date"
              name="date"
              value={formData.date}
              onChange={handleInputChange}
              className="w-full px-3 py-2 border border-gray-300 rounded-md"
              required
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              24小时前价格 (可选)
            </label>
            <input
              type="number"
              name="price_t_24"
              value={formData.price_t_24}
              onChange={handleInputChange}
              placeholder="元/MWh"
              className="w-full px-3 py-2 border border-gray-300 rounded-md"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              48小时前价格 (可选)
            </label>
            <input
              type="number"
              name="price_t_48"
              value={formData.price_t_48}
              onChange={handleInputChange}
              placeholder="元/MWh"
              className="w-full px-3 py-2 border border-gray-300 rounded-md"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              168小时前价格 (可选)
            </label>
            <input
              type="number"
              name="price_t_168"
              value={formData.price_t_168}
              onChange={handleInputChange}
              placeholder="元/MWh"
              className="w-full px-3 py-2 border border-gray-300 rounded-md"
            />
          </div>
          <div className="col-span-2">
            <button
              type="submit"
              disabled={loading}
              className="w-full bg-blue-600 text-white py-2 px-4 rounded-md hover:bg-blue-700 disabled:bg-gray-400"
            >
              {loading ? '预测中...' : '预测'}
            </button>
          </div>
        </form>

        {error && (
          <div className="mt-4 p-4 bg-red-100 text-red-700 rounded-md">
            {error}
          </div>
        )}
      </div>

      {predictions && (
        <>
          <div className="bg-white rounded-lg shadow p-6">
            <h2 className="text-xl font-semibold mb-4">预测结果</h2>
            <div className="grid grid-cols-3 gap-4 mb-4">
              <div className="text-center p-4 bg-gray-50 rounded-lg">
                <div className="text-2xl font-bold text-blue-600">{stats.mean}</div>
                <div className="text-sm text-gray-600">平均价格</div>
              </div>
              <div className="text-center p-4 bg-gray-50 rounded-lg">
                <div className="text-2xl font-bold text-red-600">{stats.max}</div>
                <div className="text-sm text-gray-600">最高价格</div>
              </div>
              <div className="text-center p-4 bg-gray-50 rounded-lg">
                <div className="text-2xl font-bold text-green-600">{stats.min}</div>
                <div className="text-sm text-gray-600">最低价格</div>
              </div>
            </div>
            <ReactECharts option={getChartOption()} style={{ height: '400px' }} />
          </div>

          <div className="bg-white rounded-lg shadow p-6">
            <h2 className="text-xl font-semibold mb-4">96点价格详情</h2>
            <div className="overflow-auto max-h-96">
              <table className="min-w-full divide-y divide-gray-200">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-4 py-2 text-left text-sm font-medium text-gray-500">时间</th>
                    <th className="px-4 py-2 text-right text-sm font-medium text-gray-500">预测价格</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200">
                  {predictions.predictions.map((p, idx) => (
                    <tr key={idx} className={idx % 2 === 0 ? 'bg-white' : 'bg-gray-50'}>
                      <td className="px-4 py-2 text-sm text-gray-900">{p.time}</td>
                      <td className="px-4 py-2 text-sm text-right text-gray-900">{p.price.toFixed(2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  )
}

export default PredictPage
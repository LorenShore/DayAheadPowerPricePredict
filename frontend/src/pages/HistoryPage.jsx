import React, { useState } from 'react'
import ReactECharts from 'echarts-for-react'

function HistoryPage() {
  const [dateRange, setDateRange] = useState({
    start_date: new Date().toISOString().split('T')[0],
    end_date: new Date().toISOString().split('T')[0],
  })
  const [historyData, setHistoryData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const handleInputChange = (e) => {
    const { name, value } = e.target
    setDateRange(prev => ({ ...prev, [name]: value }))
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setLoading(true)
    setError(null)

    try {
      const response = await fetch('/api/history', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(dateRange),
      })

      if (!response.ok) {
        throw new Error('获取历史数据失败')
      }

      const data = await response.json()
      setHistoryData(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  const getChartOption = () => {
    if (!historyData || !historyData.data) return {}

    // 按日期分组
    const dateGroups = {}
    historyData.data.forEach(item => {
      if (!dateGroups[item.date]) {
        dateGroups[item.date] = []
      }
      dateGroups[item.date].push(item)
    })

    // 取第一个日期的数据展示
    const dates = Object.keys(dateGroups).sort()
    if (dates.length === 0) return {}

    const firstDate = dates[0]
    const points = dateGroups[firstDate].sort((a, b) => {
      const timeA = a.time.split(':').map(Number)
      const timeB = b.time.split(':').map(Number)
      return (timeA[0] * 60 + timeA[1]) - (timeB[0] * 60 + timeB[1])
    })

    const times = points.map(p => p.time)
    const prices = points.map(p => p.price)

    return {
      title: {
        text: `${firstDate} 历史实际价格`,
      },
      tooltip: {
        trigger: 'axis',
      },
      xAxis: {
        type: 'category',
        data: times,
        name: '时间',
        axisLabel: {
          interval: 11,
          rotate: 45,
        },
      },
      yAxis: {
        type: 'value',
        name: '价格 (元/MWh)',
      },
      series: [
        {
          name: '实际价格',
          type: 'line',
          data: prices,
          smooth: true,
          areaStyle: {
            color: 'rgba(34, 197, 94, 0.2)',
          },
          lineStyle: {
            color: '#22c55e',
            width: 2,
          },
          itemStyle: {
            color: '#22c55e',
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

  const getStats = () => {
    if (!historyData || !historyData.data || historyData.data.length === 0) {
      return null
    }

    const prices = historyData.data.map(p => p.price)
    const sum = prices.reduce((a, b) => a + b, 0)
    const mean = sum / prices.length
    const max = Math.max(...prices)
    const min = Math.min(...prices)

    return { mean: mean.toFixed(2), max: max.toFixed(2), min: min.toFixed(2) }
  }

  const stats = getStats()

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-lg shadow p-6">
        <h2 className="text-xl font-semibold mb-4">历史数据查询</h2>
        <form onSubmit={handleSubmit} className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              开始日期
            </label>
            <input
              type="date"
              name="start_date"
              value={dateRange.start_date}
              onChange={handleInputChange}
              className="w-full px-3 py-2 border border-gray-300 rounded-md"
              required
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">
              结束日期
            </label>
            <input
              type="date"
              name="end_date"
              value={dateRange.end_date}
              onChange={handleInputChange}
              className="w-full px-3 py-2 border border-gray-300 rounded-md"
              required
            />
          </div>
          <div className="col-span-2">
            <button
              type="submit"
              disabled={loading}
              className="w-full bg-green-600 text-white py-2 px-4 rounded-md hover:bg-green-700 disabled:bg-gray-400"
            >
              {loading ? '查询中...' : '查询历史数据'}
            </button>
          </div>
        </form>

        {error && (
          <div className="mt-4 p-4 bg-red-100 text-red-700 rounded-md">
            {error}
          </div>
        )}
      </div>

      {historyData && (
        <>
          <div className="bg-white rounded-lg shadow p-6">
            <h2 className="text-xl font-semibold mb-4">数据统计</h2>
            <p className="text-gray-600 mb-4">
              共找到 {historyData.count} 条记录
            </p>
            {stats && (
              <div className="grid grid-cols-3 gap-4 mb-4">
                <div className="text-center p-4 bg-gray-50 rounded-lg">
                  <div className="text-2xl font-bold text-green-600">{stats.mean}</div>
                  <div className="text-sm text-gray-600">平均价格</div>
                </div>
                <div className="text-center p-4 bg-gray-50 rounded-lg">
                  <div className="text-2xl font-bold text-red-600">{stats.max}</div>
                  <div className="text-sm text-gray-600">最高价格</div>
                </div>
                <div className="text-center p-4 bg-gray-50 rounded-lg">
                  <div className="text-2xl font-bold text-blue-600">{stats.min}</div>
                  <div className="text-sm text-gray-600">最低价格</div>
                </div>
              </div>
            )}
            <ReactECharts option={getChartOption()} style={{ height: '400px' }} />
          </div>

          <div className="bg-white rounded-lg shadow p-6">
            <h2 className="text-xl font-semibold mb-4">数据详情</h2>
            <div className="overflow-auto max-h-96">
              <table className="min-w-full divide-y divide-gray-200">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-4 py-2 text-left text-sm font-medium text-gray-500">日期</th>
                    <th className="px-4 py-2 text-left text-sm font-medium text-gray-500">时间</th>
                    <th className="px-4 py-2 text-right text-sm font-medium text-gray-500">价格</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200">
                  {historyData.data.slice(0, 100).map((item, idx) => (
                    <tr key={idx} className={idx % 2 === 0 ? 'bg-white' : 'bg-gray-50'}>
                      <td className="px-4 py-2 text-sm text-gray-900">{item.date}</td>
                      <td className="px-4 py-2 text-sm text-gray-900">{item.time}</td>
                      <td className="px-4 py-2 text-sm text-right text-gray-900">{item.price.toFixed(2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {historyData.data.length > 100 && (
                <p className="text-center text-gray-500 py-2">
                  显示前100条，共 {historyData.count} 条记录
                </p>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  )
}

export default HistoryPage
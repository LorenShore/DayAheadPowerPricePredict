import React, { useState } from 'react'
import PredictPage from './pages/PredictPage'
import HistoryPage from './pages/HistoryPage'
import SensitivityPage from './pages/SensitivityPage'

function App() {
  const [currentPage, setCurrentPage] = useState('predict')

  return (
    <div className="min-h-screen bg-gray-100">
      {/* 导航栏 */}
      <nav className="bg-blue-600 text-white p-4">
        <div className="container mx-auto flex items-center justify-between">
          <h1 className="text-xl font-bold">日前电价预测系统</h1>
          <div className="flex space-x-4">
            <button
              onClick={() => setCurrentPage('predict')}
              className={`px-4 py-2 rounded ${
                currentPage === 'predict' ? 'bg-blue-800' : 'hover:bg-blue-700'
              }`}
            >
              预测
            </button>
            <button
              onClick={() => setCurrentPage('history')}
              className={`px-4 py-2 rounded ${
                currentPage === 'history' ? 'bg-blue-800' : 'hover:bg-blue-700'
              }`}
            >
              历史对比
            </button>
            <button
              onClick={() => setCurrentPage('sensitivity')}
              className={`px-4 py-2 rounded ${
                currentPage === 'sensitivity' ? 'bg-blue-800' : 'hover:bg-blue-700'
              }`}
            >
              敏感性分析
            </button>
          </div>
        </div>
      </nav>

      {/* 页面内容 */}
      <main className="container mx-auto p-4">
        {currentPage === 'predict' && <PredictPage />}
        {currentPage === 'history' && <HistoryPage />}
        {currentPage === 'sensitivity' && <SensitivityPage />}
      </main>
    </div>
  )
}

export default App
import { useEffect, useRef, useState } from 'react'
import * as echarts from 'echarts/core'
import { BarChart, LineChart } from 'echarts/charts'
import { GridComponent, LegendComponent, TooltipComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import { buildChart, type ChartSpec } from './chart'

// 只注册用到的图表与组件，而不是 import 整个 echarts（打包体积从 1.18MB 降下来）
echarts.use([BarChart, LineChart, GridComponent, LegendComponent, TooltipComponent, CanvasRenderer])

interface Attempt {
  attempt: number
  sql: string
  error: string
}

interface AskResult {
  ok: boolean
  question?: string
  explanation?: string
  sql?: string
  columns?: string[]
  rows?: (string | number | boolean | null)[][]
  row_count?: number
  truncated?: boolean
  attempts?: Attempt[]
  reason?: string
  error?: string
}

interface Health {
  ok: boolean
  model?: string
  mock?: boolean
}

const SAMPLES = [
  '2026 年 10 月销售额最高的三个品类是哪些？',
  '哪个地区的订单总数最多（包含已取消订单）？',
  '各退款原因的退款金额排行？',
  '2026 年每月订单量是多少？',
]

function ChartView({ spec }: { spec: ChartSpec }) {
  const box = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!box.current) return
    const chart = echarts.init(box.current)
    chart.setOption({
      tooltip: { trigger: 'axis' },
      legend: spec.series.length > 1 ? { top: 0 } : undefined,
      grid: { left: 56, right: 24, top: spec.series.length > 1 ? 40 : 20, bottom: 48, containLabel: true },
      xAxis: {
        type: 'category',
        name: spec.xName,
        nameLocation: 'middle',
        nameGap: 30,
        data: spec.x,
        axisLabel: { rotate: spec.x.length > 8 ? 30 : 0, color: '#6b7280' },
      },
      yAxis: { type: 'value', splitLine: { lineStyle: { color: '#eef0f4' } } },
      series: spec.series.map((s) => ({
        name: s.name,
        type: spec.type,
        data: s.data,
        smooth: spec.type === 'line',
        areaStyle: spec.type === 'line' ? { opacity: 0.08 } : undefined,
        itemStyle: { borderRadius: spec.type === 'bar' ? [4, 4, 0, 0] : 0 },
      })),
      color: ['#0f766e', '#2563eb', '#d97706'],
    })

    const onResize = () => chart.resize()
    window.addEventListener('resize', onResize)
    return () => {
      window.removeEventListener('resize', onResize)
      chart.dispose()
    }
  }, [spec])

  return <div ref={box} className="chart" />
}

function CellText({ value }: { value: string | number | boolean | null }) {
  if (value === null || value === undefined) return <span className="null">NULL</span>
  return <>{String(value)}</>
}

export default function App() {
  const [question, setQuestion] = useState('')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<AskResult | null>(null)
  const [error, setError] = useState('')
  const [elapsed, setElapsed] = useState<number | null>(null)
  const [health, setHealth] = useState<Health | null>(null)
  const [copied, setCopied] = useState(false)
  const [history, setHistory] = useState<string[]>([])

  useEffect(() => {
    fetch('/api/health')
      .then((response) => response.json())
      .then((data: Health) => setHealth(data))
      .catch(() => setHealth({ ok: false }))

    // 分享链接：/?q=问题 → 打开后自动提问
    const preset = new URLSearchParams(window.location.search).get('q')
    if (preset && preset.trim()) void submit(preset.trim())
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  async function submit(text?: string) {
    const q = (text ?? question).trim()
    if (!q || loading) return

    setLoading(true)
    setError('')
    setResult(null)
    setCopied(false)
    setQuestion(q)

    const started = performance.now()
    try {
      const response = await fetch('/api/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: q }),
      })
      const data: AskResult = await response.json()
      setElapsed(Math.round(performance.now() - started))
      setResult(data)
      setHistory((old) => [q, ...old.filter((item) => item !== q)].slice(0, 5))
    } catch (cause) {
      setError('请求失败：' + String(cause))
    } finally {
      setLoading(false)
    }
  }

  const columns = result?.columns ?? []
  const rows = result?.rows ?? []
  const chart = result?.ok ? buildChart(columns, rows) : null

  return (
    <div className="page">
      <header className="top">
        <div className="brand">
          <span className="mark">BI</span>
          <div>
            <h1>Chat BI</h1>
            <p>用中文问数据，直接得到 SQL、表格和图表</p>
          </div>
        </div>
        <div className={`status ${health?.ok ? 'status-on' : ''}`}>
          <i />
          {health?.ok ? `${health.model} · 在线${health.mock ? '（演示）' : ''}` : '服务未连接'}
        </div>
      </header>

      <section className="card ask">
        <textarea
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
              event.preventDefault()
              void submit()
            }
          }}
          rows={2}
          maxLength={500}
          placeholder="例如：2026 年 10 月各品类销售额排名前三？"
        />
        <button className="go" type="button" onClick={() => void submit()} disabled={loading || !question.trim()}>
          {loading ? '查询中…' : '查询'}
        </button>
        <div className="chips">
          {SAMPLES.map((sample) => (
            <button key={sample} type="button" className="chip" onClick={() => void submit(sample)}>
              {sample}
            </button>
          ))}
        </div>
      </section>

      {history.length > 0 && (
        <div className="history">
          最近：
          {history.map((item) => (
            <button key={item} type="button" className="history-item" onClick={() => void submit(item)}>
              {item}
            </button>
          ))}
        </div>
      )}

      {error && <div className="card error">{error}</div>}

      {loading && (
        <div className="card loading">
          <span className="dot" />
          正在生成 SQL 并查询数据…
        </div>
      )}

      {result && !result.ok && (
        <div className="card fail">
          <strong>没能回答这个问题</strong>
          <p>{result.reason || result.error || '未知错误'}</p>
          {result.attempts && result.attempts.length > 0 && (
            <details>
              <summary>查看 {result.attempts.length} 次失败尝试</summary>
              {result.attempts.map((attempt) => (
                <pre key={attempt.attempt}>{attempt.sql}\n\n{attempt.error}</pre>
              ))}
            </details>
          )}
        </div>
      )}

      {result?.ok && (
        <section className="card result">
          <div className="result-head">
            <span className="tag">SQL</span>
            <span className="meta">
              {result.row_count} 行{result.truncated ? '（已截断，最多显示 200 行）' : ''}
              {elapsed !== null ? ` · 耗时 ${(elapsed / 1000).toFixed(1)}s` : ''}
              {result.attempts && result.attempts.length > 0
                ? ` · 出错后重写 ${result.attempts.length} 次成功`
                : ''}
            </span>
            <button
              type="button"
              className="copy"
              onClick={() => {
                void navigator.clipboard.writeText(result.sql ?? '')
                setCopied(true)
                window.setTimeout(() => setCopied(false), 1200)
              }}
            >
              {copied ? '已复制' : '复制 SQL'}
            </button>
          </div>

          {result.explanation && <p className="explanation">{result.explanation}</p>}
          <pre className="sql">{result.sql}</pre>

          {chart && (
            <div className="chart-wrap">
              <ChartView spec={chart} />
            </div>
          )}

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  {columns.map((column) => (
                    <th key={column}>{column}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((row, rowIndex) => (
                  <tr key={rowIndex}>
                    {row.map((cell, cellIndex) => (
                      <td key={cellIndex}>
                        <CellText value={cell} />
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
            {rows.length === 0 && <p className="empty">查询成功，但没有返回数据。</p>}
          </div>
        </section>
      )}

      <footer>
        DuckDB 只读连接 · SQL 语法树校验 · 最多 LIMIT 200 行 · 出错自动重写（最多 3 轮）
      </footer>
    </div>
  )
}

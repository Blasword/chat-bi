import { useEffect, useRef, useState } from 'react'
import * as echarts from 'echarts/core'
import { BarChart, LineChart } from 'echarts/charts'
import { GridComponent, LegendComponent, TooltipComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import { buildChart, type ChartSpec } from './chart'

// 只注册用到的图表与组件，而不是 import 整个 echarts（打包体积小一半）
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
  display_columns?: string[]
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
  tables?: Record<string, number>
  dataset?: string
}

const SAMPLES = [
  '2026 年 10 月，山野优选哪三个品类的销售额最高？',
  '2026 年每个月有多少订单？',
  '各类退款原因的退款金额是多少？',
  '2026 年 10 月比 9 月的销售额增长了多少？',
  '累计消费最高的客户是谁？',
]

const fmt = new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 2 })

function pretty(value: string | number | boolean | null): string {
  if (value === null || value === undefined) return '—'
  if (typeof value === 'number') return fmt.format(value)
  if (typeof value === 'boolean') return value ? '是' : '否'
  return String(value)
}

function ChartView({ spec }: { spec: ChartSpec }) {
  const box = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!box.current) return
    const chart = echarts.init(box.current)
    const showLabels = spec.x.length <= 8 && spec.series.length === 1

    chart.setOption({
      color: ['#0f766e', '#2563eb', '#d97706'],
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        valueFormatter: (value: unknown) => (typeof value === 'number' ? fmt.format(value) : String(value ?? '')),
      },
      legend: spec.series.length > 1 ? { top: 0, textStyle: { color: '#475569' } } : undefined,
      grid: { left: 12, right: 18, top: spec.series.length > 1 ? 40 : 30, bottom: 12, containLabel: true },
      xAxis: {
        type: 'category',
        data: spec.x,
        axisTick: { show: false },
        axisLine: { lineStyle: { color: '#dbe2ea' } },
        axisLabel: { color: '#64748b', interval: 0, rotate: spec.x.length > 8 ? 30 : 0 },
      },
      yAxis: {
        type: 'value',
        splitLine: { lineStyle: { color: '#eef2f7' } },
        axisLabel: {
          color: '#64748b',
          formatter: (value: number) => (Math.abs(value) >= 10000 ? `${value / 10000}万` : String(value)),
        },
      },
      series: spec.series.map((s) => ({
        name: s.name,
        type: spec.type,
        data: s.data,
        smooth: spec.type === 'line',
        symbolSize: 6,
        barMaxWidth: 46,
        itemStyle: { borderRadius: spec.type === 'bar' ? [6, 6, 0, 0] : 0 },
        areaStyle: spec.type === 'line' ? { opacity: 0.08 } : undefined,
        label: showLabels
          ? {
              show: true,
              position: 'top',
              color: '#64748b',
              fontSize: 11,
              formatter: (p: unknown) => fmt.format(Number((p as { value?: number }).value ?? 0)),
            }
          : undefined,
      })),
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
      setHistory((old) => [q, ...old.filter((item) => item !== q)].slice(0, 4))
    } catch (cause) {
      setError('请求失败：' + String(cause))
    } finally {
      setLoading(false)
    }
  }

  const columns = result?.columns ?? []
  const labels = result?.display_columns && result.display_columns.length === columns.length
    ? result.display_columns
    : columns
  const rows = result?.rows ?? []
  const chart = result?.ok ? buildChart(labels, rows) : null
  const numericIndexes = columns.map((_, index) => rows.length > 0 && rows.every((row) => typeof row[index] === 'number'))

  return (
    <div className="page">
      <header className="hero">
        <div className="hero-top">
          <div className="brand">
            <span className="mark">问</span>
            <div>
              <div className="brand-name">问数 · Chat BI</div>
              <div className="brand-sub">自然语言数据分析</div>
            </div>
          </div>
          <div className={`status ${health?.ok ? 'status-on' : ''}`}>
            <i />
            {health?.ok ? `${health.model} · 在线${health.mock ? '（演示）' : ''}` : '服务未连接'}
          </div>
        </div>

        <h1>
          用中文问经营数据，<span>不用自己写 SQL</span>
        </h1>
        <p className="lede">
          问山野优选的订单、客户、商品和退款。系统会把你的问题变成 SQL，先做安全校验，再在只读连接上执行，
          直接给你结论、图表和表格。
        </p>

        <div className="provenance">
          <span className="data-pill">演示数据 · 山野优选电商（脚本生成，非真实经营数据）</span>
          <details>
            <summary>数据从哪来？</summary>
            <p>
              这份数据由 <code>scripts/generate_data.py</code> 以固定随机种子 42 生成，是<strong>模拟数据</strong>，
              不代表任何真实公司。共 6 张表：region 8 行、customers 400 行、products 36 行、orders 5000 行、
              order_items 12476 行、refunds 502 行。换真实数据只需替换 DuckDB 文件并调整表说明。
            </p>
          </details>
        </div>
      </header>

      {health?.ok && health.tables && (
        <section className="stats">
          {[
            ['订单', health.tables.orders],
            ['客户', health.tables.customers],
            ['商品', health.tables.products],
            ['退款记录', health.tables.refunds],
          ].map(([label, value]) => (
            <div className="stat" key={label as string}>
              <span>{label}</span>
              <strong>{fmt.format(Number(value))}</strong>
            </div>
          ))}
        </section>
      )}

      <section className="card ask">
        <label className="ask-label" htmlFor="ask-input">
          想问这份数据什么？
        </label>
        <div className="ask-row">
          <textarea
            id="ask-input"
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
            placeholder="例如：2026 年 10 月，山野优选哪三个品类的销售额最高？"
          />
          <button className="go" type="button" onClick={() => void submit()} disabled={loading || !question.trim()}>
            {loading ? '查询中…' : '开始分析'}
          </button>
        </div>
        <div className="samples">
          <span className="samples-title">试试这样问</span>
          {SAMPLES.map((sample) => (
            <button key={sample} type="button" className="chip" onClick={() => void submit(sample)}>
              {sample}
            </button>
          ))}
        </div>
      </section>

      {history.length > 0 && (
        <div className="history">
          <span>最近问过</span>
          {history.map((item) => (
            <button key={item} type="button" className="history-item" onClick={() => void submit(item)}>
              {item}
            </button>
          ))}
        </div>
      )}

      {error && <div className="card fail">{error}</div>}

      {loading && (
        <div className="card loading">
          <span className="spinner" />
          正在理解问题、生成 SQL 并查询数据…
        </div>
      )}

      {result && !result.ok && (
        <div className="card fail">
          <strong>这个问题我回答不了</strong>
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
            <span className="answer-tag">分析结果</span>
            <span className="meta">
              {result.row_count} 行{result.truncated ? '（已截断，最多显示 200 行）' : ''}
              {elapsed !== null ? ` · 耗时 ${(elapsed / 1000).toFixed(1)} 秒` : ''}
              {result.attempts && result.attempts.length > 0 ? ` · 自动修正 SQL ${result.attempts.length} 次后成功` : ''}
            </span>
          </div>

          {result.explanation && <p className="explanation">{result.explanation}</p>}

          {chart && (
            <div className="chart-wrap">
              <ChartView spec={chart} />
            </div>
          )}

          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  {labels.map((column, index) => (
                    <th key={column + index} className={numericIndexes[index] ? 'num' : ''}>
                      {column}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((row, rowIndex) => (
                  <tr key={rowIndex}>
                    {row.map((cell, cellIndex) => (
                      <td key={cellIndex} className={numericIndexes[cellIndex] ? 'num' : ''}>
                        {pretty(cell)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
            {rows.length === 0 && <p className="empty">查询成功，但没有返回数据。</p>}
          </div>

          <details className="sql-details">
            <summary>查看生成的 SQL（给想核对的人看）</summary>
            <div className="sql-box">
              <pre className="sql">{result.sql}</pre>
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
          </details>
        </section>
      )}

      <footer>
        模型生成 SQL · 语法树安全校验 · DuckDB 只读连接 · 最多返回 200 行 · 出错自动重写（最多 3 轮）
      </footer>
    </div>
  )
}

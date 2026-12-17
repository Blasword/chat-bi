/** 根据查询结果猜一个最合适的图表：1 个维度列 + 若干数值列。
 *  日期型维度用折线，其余用柱状；行数太多或列不匹配就不画图，只给表格。
 */
export type Cell = string | number | boolean | null

export interface ChartSpec {
  type: 'bar' | 'line'
  x: string[]
  xName: string
  series: { name: string; data: number[] }[]
}

const DATE_NAME = /(date|day|month|year|日期|时间|月|年|日)/i
const DATE_VALUE = /^\d{4}(-\d{2})?(-\d{2})?/

export function buildChart(columns: string[], rows: Cell[][]): ChartSpec | null {
  if (rows.length === 0 || columns.length < 2) return null

  const numeric: number[] = []
  columns.forEach((_, index) => {
    if (rows.some((row) => typeof row[index] === 'number')) numeric.push(index)
  })
  if (numeric.length === 0) return null

  const dimIndex = columns.findIndex((_, index) => !numeric.includes(index))
  if (dimIndex < 0) return null

  // 图表最多展示 40 个点，剩下看表格
  const shown = rows.slice(0, 40)
  const firstValue = shown[0][dimIndex]
  const isDate =
    DATE_NAME.test(columns[dimIndex]) ||
    (typeof firstValue === 'string' && DATE_VALUE.test(firstValue))

  return {
    type: isDate && shown.length > 2 ? 'line' : 'bar',
    xName: columns[dimIndex],
    x: shown.map((row) => String(row[dimIndex] ?? '')),
    series: numeric.slice(0, 3).map((index) => ({
      name: columns[index],
      data: shown.map((row) => Number(row[index] ?? 0)),
    })),
  }
}

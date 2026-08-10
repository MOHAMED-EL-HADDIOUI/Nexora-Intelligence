import {
  ResponsiveContainer,
  LineChart, Line,
  BarChart, Bar,
  AreaChart, Area,
  PieChart, Pie, Cell,
  ScatterChart, Scatter,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend,
  LineProps, AreaProps,
} from 'recharts'

const COLORS = [
  '#2563eb', '#7c3aed', '#db2777', '#ea580c', '#16a34a',
  '#0891b2', '#ca8a04', '#dc2626', '#4f46e5', '#059669',
]

interface ChartRendererProps {
  chartType?: string | null
  columns: string[]
  rows: any[][]
  height?: number
}

function isNumericColumn(rows: any[][], idx: number): boolean {
  return rows.some((r) => typeof r[idx] === 'number' && isFinite(r[idx]))
}

function toChartData(columns: string[], rows: any[][]): Record<string, any>[] {
  return rows.map((row) => {
    const obj: Record<string, any> = {}
    columns.forEach((col, i) => {
      obj[col] = row[i]
    })
    return obj
  })
}

export function ChartRenderer({ chartType, columns, rows, height = 300 }: ChartRendererProps) {
  if (!columns.length || !rows.length) {
    return (
      <div className="flex items-center justify-center h-full text-gray-400 text-sm">
        No data to display
      </div>
    )
  }

  const data = toChartData(columns, rows)
  const xKey = columns[0]
  const numericCols = columns.filter((_, i) => i > 0 && isNumericColumn(rows, i))
  const valueKeys = numericCols.length > 0 ? numericCols : columns.slice(1)

  switch (chartType) {
    case 'line':
    case 'area': {
      const ChartComp = chartType === 'line' ? LineChart : AreaChart
      const SeriesComp = (chartType === 'line' ? Line : Area) as React.ComponentType<LineProps | AreaProps>
      return (
        <ResponsiveContainer width="100%" height={height}>
          <ChartComp data={data} margin={{ top: 8, right: 16, left: 0, bottom: 8 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
            <XAxis dataKey={xKey} tick={{ fontSize: 12 }} />
            <YAxis tick={{ fontSize: 12 }} />
            <Tooltip />
            <Legend />
            {valueKeys.map((key, i) => (
              <SeriesComp
                key={key}
                type="monotone"
                dataKey={key}
                stroke={COLORS[i % COLORS.length]}
                fill={chartType === 'area' ? COLORS[i % COLORS.length] : undefined}
                fillOpacity={chartType === 'area' ? 0.2 : undefined}
                strokeWidth={2}
                dot={false}
              />
            ))}
          </ChartComp>
        </ResponsiveContainer>
      )
    }

    case 'bar':
      return (
        <ResponsiveContainer width="100%" height={height}>
          <BarChart data={data} margin={{ top: 8, right: 16, left: 0, bottom: 8 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
            <XAxis dataKey={xKey} tick={{ fontSize: 12 }} />
            <YAxis tick={{ fontSize: 12 }} />
            <Tooltip />
            <Legend />
            {valueKeys.map((key, i) => (
              <Bar key={key} dataKey={key} fill={COLORS[i % COLORS.length]} radius={[4, 4, 0, 0]} />
            ))}
          </BarChart>
        </ResponsiveContainer>
      )

    case 'pie':
    case 'donut': {
      const nameKey = xKey
      const valueKey = valueKeys[0]
      if (!valueKey) return <FallbackTable columns={columns} rows={rows} />
      return (
        <ResponsiveContainer width="100%" height={height}>
          <PieChart>
            <Pie
              data={data}
              dataKey={valueKey}
              nameKey={nameKey}
              cx="50%"
              cy="50%"
              innerRadius={chartType === 'donut' ? '55%' : 0}
              outerRadius="80%"
              label={({ name, percent }: any) => `${name} (${(percent * 100).toFixed(0)}%)`}
              labelLine={false}
            >
              {data.map((_, i) => (
                <Cell key={i} fill={COLORS[i % COLORS.length]} />
              ))}
            </Pie>
            <Tooltip />
            <Legend />
          </PieChart>
        </ResponsiveContainer>
      )
    }

    case 'scatter': {
      const yKey = valueKeys[0]
      if (!yKey) return <FallbackTable columns={columns} rows={rows} />
      return (
        <ResponsiveContainer width="100%" height={height}>
          <ScatterChart margin={{ top: 8, right: 16, left: 0, bottom: 8 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
            <XAxis dataKey={xKey} name={xKey} tick={{ fontSize: 12 }} />
            <YAxis dataKey={yKey} name={yKey} tick={{ fontSize: 12 }} />
            <Tooltip cursor={{ strokeDasharray: '3 3' }} />
            <Scatter data={data} fill={COLORS[0]} />
          </ScatterChart>
        </ResponsiveContainer>
      )
    }

    case 'metric': {
      const value = rows[0]?.[0]
      return (
        <div className="flex flex-col items-center justify-center h-full py-8">
          <p className="text-4xl font-bold text-gray-900">
            {typeof value === 'number' ? value.toLocaleString() : String(value ?? '—')}
          </p>
          <p className="text-sm text-gray-500 mt-2">{columns[0]}</p>
        </div>
      )
    }

    case 'table':
    default:
      return <FallbackTable columns={columns} rows={rows} />
  }
}

function FallbackTable({ columns, rows }: { columns: string[]; rows: any[][] }) {
  return (
    <div className="overflow-auto h-full">
      <table className="min-w-full text-sm">
        <thead className="bg-gray-50 sticky top-0">
          <tr>
            {columns.map((col) => (
              <th key={col} className="px-3 py-2 text-left font-medium text-gray-600 border-b">
                {col}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.slice(0, 100).map((row, i) => (
            <tr key={i} className="border-b border-gray-100 hover:bg-gray-50">
              {row.map((cell, j) => (
                <td key={j} className="px-3 py-2 text-gray-700">
                  {cell === null || cell === undefined ? '—' : String(cell)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {rows.length > 100 && (
        <p className="text-xs text-gray-400 px-3 py-2">Showing first 100 of {rows.length} rows</p>
      )}
    </div>
  )
}

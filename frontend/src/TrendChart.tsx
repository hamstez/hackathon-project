import { useEffect, useRef } from 'react'
import * as echarts from 'echarts'
import type { HourlyPoint } from './api'

type Props = { points: HourlyPoint[] }

export function TrendChart({ points }: Props) {
  const element = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!element.current) return
    const chart = echarts.init(element.current)
    chart.setOption({
      color: ['#91a0b5', '#247b70', '#d58b55'],
      grid: { left: 48, right: 20, top: 30, bottom: 45 },
      tooltip: { trigger: 'axis', backgroundColor: '#162334', borderWidth: 0, textStyle: { color: '#fff' } },
      legend: { top: 0, right: 12, textStyle: { color: '#778397' } },
      xAxis: {
        type: 'category',
        boundaryGap: false,
        data: points.map((point) => new Date(point.hour_start).toLocaleString('ru-RU', { day: '2-digit', month: '2-digit', hour: '2-digit' })),
        axisLine: { lineStyle: { color: '#e5e9ef' } },
        axisLabel: { color: '#8792a2', hideOverlap: true },
      },
      yAxis: {
        type: 'value',
        splitLine: { lineStyle: { color: '#edf0f4', type: 'dashed' } },
        axisLabel: { color: '#8792a2' },
      },
      series: [
        { name: 'План', type: 'line', smooth: true, symbol: 'none', data: points.map((point) => point.planned_qty), lineStyle: { width: 2, type: 'dashed' } },
        { name: 'Факт', type: 'line', smooth: true, symbol: 'circle', symbolSize: 5, data: points.map((point) => point.good_qty), lineStyle: { width: 3 }, areaStyle: { opacity: 0.08 } },
        { name: 'Брак', type: 'line', smooth: true, symbol: 'none', data: points.map((point) => point.defect_qty), lineStyle: { width: 2 } },
      ],
    })
    const observer = new ResizeObserver(() => chart.resize())
    observer.observe(element.current)
    return () => {
      observer.disconnect()
      chart.dispose()
    }
  }, [points])

  return <div ref={element} style={{ width: '100%', height: 310 }} aria-label="Почасовой график выпуска" />
}

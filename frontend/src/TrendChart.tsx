import { useEffect, useRef } from 'react'
import * as echarts from 'echarts'
import type { DowntimeReport, HourlyPoint } from './api'

type Props = { points: HourlyPoint[]; events: DowntimeReport['events'] }

export function TrendChart({ points, events }: Props) {
  const element = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!element.current) return
    const chart = echarts.init(element.current)
    const downtimeMarks = events.flatMap((event) => {
      const start = new Date(event.starts_at).getTime()
      const end = new Date(event.ends_at).getTime()
      const index = points.findIndex((point) => {
        const hour = new Date(point.hour_start).getTime()
        return point.area === event.area && hour < end && hour + 3600000 > start
      })
      return index < 0 ? [] : [{
        name: event.reason + ' · ' + event.machine_code,
        coord: [index, points[index].good_qty],
        value: event.duration_minutes + ' мин',
      }]
    })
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
        { name: 'План', type: 'line', smooth: true, symbol: 'none', data: points.map((point) => point.planned_qty), areaStyle: { opacity: 0.10 }, lineStyle: { width: 2, type: 'dashed' } },
        { name: 'Факт', type: 'line', smooth: true, symbol: 'circle', symbolSize: 5, data: points.map((point) => point.good_qty), lineStyle: { width: 3 }, areaStyle: { opacity: 0.08 }, markPoint: { symbol: 'pin', symbolSize: 38, itemStyle: { color: '#d58b55' }, label: { color: '#fff', fontSize: 9 }, data: downtimeMarks } },
        { name: 'Брак', type: 'line', smooth: true, symbol: 'none', data: points.map((point) => point.defect_qty), lineStyle: { width: 2 } },
      ],
    })
    const observer = new ResizeObserver(() => chart.resize())
    observer.observe(element.current)
    return () => {
      observer.disconnect()
      chart.dispose()
    }
  }, [points, events])

  return <div ref={element} style={{ width: '100%', height: 310 }} aria-label="Почасовой график выпуска" />
}

import { Table, TableBody, TableCell, TableHead, TableRow, Typography } from '@mui/material'
import { TrendChart } from './TrendChart'
import type { ChatReply, Overview } from './api'

const fmt = (n: number | null) => n === null ? '—' : new Intl.NumberFormat('ru-RU').format(n)

export function ShiftBars({ rows }: { rows: Overview['shift_areas'] }) {
  const grouped = new Map<string, { plan: number; good: number }>()
  for (const r of rows) {
    const key = r.work_date + ' · смена ' + r.shift
    const v = grouped.get(key) ?? { plan: 0, good: 0 }
    v.plan += r.planned_qty
    v.good += r.good_qty
    grouped.set(key, v)
  }
  const max = Math.max(1, ...Array.from(grouped.values()).flatMap(v => [v.plan, v.good]))
  return <div style={{ margin: '16px 0' }}>
    <Typography variant="h6">План и факт по сменам</Typography>
    <Typography variant="caption">Серый — план, зелёный — годный выпуск</Typography>
    {Array.from(grouped).sort(([a], [b]) => a.localeCompare(b)).map(([key, v]) => <div key={key} style={{ marginTop: 8 }}>
      <Typography variant="caption">{key} · {fmt(v.good)} / {fmt(v.plan)}</Typography>
      <div style={{ width: (v.plan / max * 100) + '%', height: 7, background: '#91a0b5' }} />
      <div style={{ width: (v.good / max * 100) + '%', height: 7, background: '#247b70' }} />
    </div>)}
  </div>
}

export function ReportResult({ reply }: { reply: ChatReply }) {
  const r = reply.result
  if (!r) return null
  if ('shift_areas' in r) return <>
    <ShiftBars rows={r.shift_areas} />
    <details open className="collapsible-table"><summary>Таблица по сменам</summary>
      <Table><TableHead><TableRow>{['Дата / смена', 'Участок', 'План', 'Факт', 'Отклонение %', 'Брак %'].map(h => <TableCell key={h}>{h}</TableCell>)}</TableRow></TableHead>
        <TableBody>{r.shift_areas.map(x => <TableRow key={x.work_date + x.shift + x.area}>
          {[x.work_date + ' / ' + x.shift, x.area, fmt(x.planned_qty), fmt(x.good_qty), fmt(x.plan_deviation_percent), fmt(x.defect_rate_percent)].map((v, i) => <TableCell key={i}>{v}</TableCell>)}
        </TableRow>)}</TableBody></Table>
    </details>
  </>
  if ('points' in r) return <TrendChart points={r.points} events={[]} />
  let headings: string[] = []
  let rows: (string | number)[][] = []
  if ('orders' in r) {
    headings = ['Заказ', 'Статус', 'Выпуск']
    rows = r.orders.map(x => [x.order_number, x.status, x.good_qty])
  } else if ('events' in r) {
    headings = ['Участок', 'Станок', 'Причина', 'Минуты']
    rows = r.events.map(x => [x.area, x.machine_name, x.reason, x.duration_minutes])
  } else if ('equipment' in r) {
    headings = ['Станок', 'Загрузка %', 'Доступность %']
    rows = r.equipment.map(x => [x.machine_name, fmt(x.load_percent), fmt(x.availability_percent)])
  } else if ('diagnostics' in r) {
    headings = ['Участок', 'Отклонение %', 'Простои', 'Причины брака']
    rows = r.diagnostics.map(x => [x.area, x.plan_deviation_percent, x.downtime_reasons.map(d => d.reason + ' · ' + d.minutes + ' мин').join(', '), x.defect_reasons.map(d => d.reason + ' · ' + d.quantity).join(', ')])
  } else if ('changes' in r && r.current && r.previous) {
    headings = ['Показатель', 'Ранее', 'Сейчас']
    rows = ([['План', 'planned_qty'], ['Выпуск', 'good_qty'], ['Брак', 'defect_qty']] as const).map(([label, key]) => [label, r.previous!.totals[key], r.current!.totals[key]])
  }
  if (!headings.length) return null
  return <BoxTable headings={headings} rows={rows} />
}

function BoxTable({ headings, rows }: { headings: string[]; rows: (string | number)[][] }) {
  return <details open className="collapsible-table" style={{ overflowX: 'auto' }}><summary>Таблица результата</summary>
    <Table><TableHead><TableRow>{headings.map(h => <TableCell key={h}>{h}</TableCell>)}</TableRow></TableHead>
      <TableBody>{rows.map((row, i) => <TableRow key={i}>{row.map((v, j) => <TableCell key={j}>{v}</TableCell>)}</TableRow>)}</TableBody>
    </Table>
  </details>
}

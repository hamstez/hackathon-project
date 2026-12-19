import { useEffect, useMemo, useState, type FormEvent } from 'react'
import {
  Alert,
  Avatar,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  FormControl,
  InputAdornment,
  MenuItem,
  Paper,
  Select,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from '@mui/material'
import { api, type Diagnostics, type ChatReply, type Comparison, type DowntimeReport, type EquipmentReport, type HourlyPoint, type Overview } from './api'
import { TrendChart } from './TrendChart'
import { ReportResult, ShiftBars } from './ReportResult'

const shiftsOptions = [5, 10, 15, 30]
const number = (value: number) => new Intl.NumberFormat('ru-RU').format(value)
const percent = (value: number | null) => value === null ? '—' : `${value.toFixed(1).replace('.', ',')}%`

function MetricCard({ label, value, detail, accent }: { label: string; value: string; detail: string; accent: string }) {
  return (
    <Card className="metric-card">
      <CardContent sx={{ p: 2.5, '&:last-child': { pb: 2.5 } }}>
        <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'flex-start' }}>
          <Box>
            <Typography variant="body2" color="text.secondary">{label}</Typography>
            <Typography variant="h5" sx={{ mt: 1.2 }}>{value}</Typography>
          </Box>
          <span className="metric-dot" style={{ background: accent }} />
        </Stack>
        <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1.3 }}>{detail}</Typography>
      </CardContent>
    </Card>
  )
}

function Dashboard() {
  const [diagnostics, setDiagnostics] = useState<Diagnostics | null>(null)
  const [shifts, setShifts] = useState(5)
  const [shiftType, setShiftType] = useState('')
  const [reportLine, setReportLine] = useState('')
  const [reportMachine, setReportMachine] = useState('')
  const [area, setArea] = useState('')
  const [overview, setOverview] = useState<Overview | null>(null)
  const [points, setPoints] = useState<HourlyPoint[]>([])
  const [chartEvents, setChartEvents] = useState<DowntimeReport['events']>([])
  const [minDowntime, setMinDowntime] = useState(0)
  const [downtime, setDowntime] = useState<DowntimeReport | null>(null)
  const [equipment, setEquipment] = useState<EquipmentReport | null>(null)
  const [comparison, setComparison] = useState<Comparison | null>(null)
  const [comparisonError, setComparisonError] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [question, setQuestion] = useState('')
  const [chatLoading, setChatLoading] = useState(false)
  const [chatReply, setChatReply] = useState<ChatReply | null>(null)
  const [chatError, setChatError] = useState('')
  const [previousIntent, setPreviousIntent] = useState<ChatReply['intent']>(null)

  useEffect(() => {
    let active = true
    api.diagnostics(shifts, shiftType, reportLine, reportMachine).then((data) => active && setDiagnostics(data))
      .catch(() => active && setDiagnostics(null))
    return () => { active = false }
  }, [shifts, shiftType, reportLine, reportMachine])

  useEffect(() => {
    let active = true
    setLoading(true)
    setError('')
    api.overview(shifts, shiftType, reportLine, reportMachine)
      .then((data) => {
        if (!active) return
        setOverview(data)
        setArea((current) => data.areas.some((item) => item.area === current) ? current : data.areas[0]?.area || '')
      })
      .catch((reason: Error) => active && setError(reason.message))
      .finally(() => active && setLoading(false))
    return () => { active = false }
  }, [shifts, shiftType, reportLine, reportMachine])

  useEffect(() => {
    let active = true
    setComparison(null)
    setComparisonError('')
    api.comparison(shifts, shiftType, reportLine, reportMachine).then((data) => active && setComparison(data))
      .catch((reason: Error) => active && setComparisonError(reason.message))
    return () => { active = false }
  }, [shifts, shiftType, reportLine, reportMachine])

  useEffect(() => {
    let active = true
    api.downtime(shifts, 0, shiftType, reportLine, reportMachine).then((data) => active && setChartEvents(data.events))
      .catch(() => active && setChartEvents([]))
    return () => { active = false }
  }, [shifts, shiftType, reportLine, reportMachine])

  useEffect(() => {
    let active = true
    api.downtime(shifts, minDowntime, shiftType, reportLine, reportMachine).then((data) => active && setDowntime(data)).catch(() => active && setDowntime(null))
    api.equipment(shifts, shiftType).then((data) => active && setEquipment(data)).catch(() => active && setEquipment(null))
    return () => { active = false }
  }, [shifts, minDowntime, shiftType, reportLine, reportMachine])

  useEffect(() => {
    if (!area) return
    let active = true
    api.trend(shifts, area, shiftType, reportLine, reportMachine)
      .then((data) => active && setPoints(data.points))
      .catch((reason: Error) => active && setError(reason.message))
    return () => { active = false }
  }, [shifts, area, shiftType, reportLine, reportMachine])

  const dateRange = useMemo(() => {
    const from = overview?.period.from
    const to = overview?.period.to
    if (!from || !to) return 'Нет данных за период'
    const fmt = (date: string) => new Date(`${date}T00:00:00`).toLocaleDateString('ru-RU', { day: 'numeric', month: 'long' })
    return `${fmt(from)} — ${fmt(to)}`
  }, [overview])

  async function submitQuestion(event: FormEvent) {
    event.preventDefault()
    if (!question.trim()) return
    setChatLoading(true)
    setChatError('')
    setChatReply(null)
    try {
      const reply = await api.ask(question.trim(), previousIntent)
      setChatReply(reply)
      if (reply.intent && reply.intent.kind !== 'unsupported' && !reply.intent.needs_clarification) {
        setPreviousIntent(reply.intent)
      }
    } catch (reason) {
      setChatError(reason instanceof Error ? reason.message : 'Не удалось выполнить запрос')
    } finally {
      setChatLoading(false)
    }
  }

  const totals = overview?.totals
  const insightDeviation = overview?.insight?.plan_deviation_percent ?? 0
  return (
    <Box className="app-shell">
      <Box component="main" className="main-area">
        <Box className="topbar">
          <Typography variant="h6">Аналитика производства</Typography>
          <Typography variant="body2" sx={{ color: error ? 'error.main' : 'success.main' }}>{error ? 'Нет подключения' : 'Подключено'}</Typography>
        </Box>

        <Box className="page-content">
          <Stack className="page-heading" direction={{ xs: 'column', sm: 'row' }} spacing={2} sx={{ justifyContent: 'space-between', alignItems: { xs: 'flex-start', sm: 'center' } }}>
            <Box><Typography variant="h4">Обзор цеха</Typography><Typography color="text.secondary" sx={{ mt: 0.7 }}>{dateRange}</Typography></Box>
            <Stack direction="row" spacing={1}>
              <FormControl size="small" sx={{ minWidth: 145 }}>
                <Select<string> value={shiftType} displayEmpty renderValue={(value) => value === "night" ? "Ночные" : value === "day" ? "Дневные" : "Все смены"} onChange={(event) => setShiftType(event.target.value)} aria-label="Тип смены для сводки">
                  <MenuItem value="">Все смены</MenuItem>
                  <MenuItem value="day">Дневные</MenuItem>
                  <MenuItem value="night">Ночные</MenuItem>
                </Select>
              </FormControl>
            <FormControl size="small" sx={{ minWidth: 170 }}>
              <Select<number> value={shifts} onChange={(event) => setShifts(Number(event.target.value))} aria-label="Период">
                {shiftsOptions.map((value) => <MenuItem key={value} value={value}>Последние {value} смен</MenuItem>)}
              </Select>
            </FormControl>
            </Stack>
          </Stack>

          {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
          {shiftType && <Typography variant="caption" color="text.secondary">Тип смены применяется к сводке, графику, простоям и оборудованию.</Typography>}
          {loading && !overview ? <Box className="loading-box"><CircularProgress size={28} /></Box> : <>
            <Box className="metric-grid">
              <MetricCard label="Плановый выпуск" value={number(totals?.planned_qty ?? 0)} detail="изделий за период" accent="#91a0b5" />
              <MetricCard label="Годный выпуск" value={number(totals?.good_qty ?? 0)} detail={`${percent(totals?.plan_deviation_percent ?? null)} к плану`} accent="#247b70" />
              <MetricCard label="Доля брака" value={percent(totals?.defect_rate_percent ?? null)} detail={`${number(totals?.defect_qty ?? 0)} изделий с браком`} accent="#d58b55" />
            </Box>

            {overview?.insight && insightDeviation < 0 && <Alert severity="warning" sx={{ mb: 2 }}>{overview.insight.area}: минимальное отклонение от плана {percent(insightDeviation)}.</Alert>}
            {!!overview?.recommendations?.length && (
              <Card className="panel table-panel">
                <CardContent>
                  <Typography variant="h6">Рекомендации</Typography>
                  {overview.recommendations.map((item) => (
                    <Box key={item.metric} sx={{ mt: 1.5 }}>
                      <Typography variant="body2" sx={{ fontWeight: 600 }}>
                        {item.area} · {item.metric === 'plan_deviation_percent' ? 'Отклонение от плана' : 'Доля брака'} {percent(item.value)}
                      </Typography>
                      <Typography variant="body2" color="text.secondary">{item.action}</Typography>
                    </Box>
                  ))}
                </CardContent>
              </Card>
            )}
            {!!diagnostics?.diagnostics.length && (
              <Card className="panel table-panel">
                <CardContent>
                  <Typography variant="h6">Диагностика отклонений</Typography>
                  <Typography variant="body2" color="text.secondary">Зарегистрированные простои на участках с отставанием от плана.</Typography>
                  {diagnostics.diagnostics.map((item) => (
                    <Box key={item.area} sx={{ mt: 2 }}>
                      <Typography variant="body2" sx={{ fontWeight: 600 }}>{item.area} · {percent(item.plan_deviation_percent)}</Typography>
                      {item.downtime_reasons.map((reason) => <Typography key={reason.reason} variant="body2">{reason.reason} · {number(reason.minutes)} мин</Typography>)}
                      <Typography variant="body2">Доля брака · {percent(item.defect_rate_percent)}</Typography>
                      {item.defect_reasons.map((reason) => <Typography key={reason.reason} variant="body2" color="text.secondary">{reason.reason} · {number(reason.quantity)} шт.</Typography>)}
                      <Typography variant="body2" color="text.secondary">{item.action}</Typography>
                    </Box>
                  ))}
                  <Typography variant="caption" color="text.secondary">Совпадение событий не подтверждает причинную связь.</Typography>
                </CardContent>
              </Card>
            )}
            <Box className="content-grid">
              <Card className="panel chart-panel">
                <CardContent sx={{ p: { xs: 2, md: 3 } }}>
                  <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1} sx={{ justifyContent: 'space-between' }}>
                    <Box><Typography variant="h6">Выпуск по часам</Typography><Typography variant="body2" color="text.secondary">План, годная продукция и брак. Оранжевая отметка — начало простоя.</Typography></Box>
                    <FormControl size="small" sx={{ minWidth: 145 }}>
                      <Select<string> value={area} onChange={(event) => setArea(event.target.value)} aria-label="Участок">
                        {(overview?.areas ?? []).map((item) => <MenuItem key={item.area} value={item.area}>{item.area}</MenuItem>)}
                      </Select>
                    </FormControl>
                  </Stack>
                  {points.length ? <TrendChart points={points} events={chartEvents} /> : <Box className="empty-chart">Для выбранного периода пока нет почасовых записей.</Box>}
                </CardContent>
              </Card>

            </Box>

            <Card className="panel table-panel">
              <CardContent sx={{ p: 0 }}>
                <Box className="panel-title-row"><Box><Typography variant="h6">Сравнение периодов</Typography><Typography variant="body2" color="text.secondary">Последние смены и предыдущие {shifts} смен</Typography></Box></Box>
                {comparisonError && <Alert severity="error">{comparisonError}</Alert>}
                {comparison && (comparison.comparable ? <Box sx={{ overflowX: 'auto' }}>
                  <details open className="collapsible-table"><summary>Показать / свернуть таблицу</summary><Table><TableHead><TableRow><TableCell>Показатель</TableCell><TableCell align="right">Ранее</TableCell><TableCell align="right">Сейчас</TableCell><TableCell align="right">Изменение</TableCell></TableRow></TableHead>
                    <TableBody>{([['План', 'planned_qty'], ['Годный выпуск', 'good_qty'], ['Брак', 'defect_qty']] as const).map(([label, key]) => <TableRow key={key}><TableCell>{label}</TableCell><TableCell align="right">{number(comparison.previous.totals[key])}</TableCell><TableCell align="right">{number(comparison.current.totals[key])}</TableCell><TableCell align="right">{percent(comparison.changes[key])}</TableCell></TableRow>)}
                      <TableRow><TableCell>Доля брака</TableCell><TableCell align="right">{percent(comparison.previous.totals.defect_rate_percent)}</TableCell><TableCell align="right">{percent(comparison.current.totals.defect_rate_percent)}</TableCell><TableCell align="right">{comparison.changes.defect_rate_percent ?? '—'} п.п.</TableCell></TableRow>
                    </TableBody>
                  </Table></details>
                </Box> : <Box className="empty-report">Недостаточно смен для сравнения двух равных периодов.</Box>)}
              </CardContent>
            </Card>

            <Card className="panel table-panel">
              <CardContent sx={{ p: 0 }}>
                <Box className="panel-title-row"><Box><Typography variant="h6">Показатели участков</Typography><Typography variant="body2" color="text.secondary">Сводные значения за выбранный период</Typography></Box><Chip label={`${overview?.period.included_shifts ?? 0} смен`} size="small" /></Box>
                <Box sx={{ overflowX: 'auto' }}>
                  <details open className="collapsible-table"><summary>Показать / свернуть таблицу</summary><Table size="medium">
                    <TableHead><TableRow><TableCell>Участок</TableCell><TableCell align="right">План, шт.</TableCell><TableCell align="right">Годный выпуск</TableCell><TableCell align="right">Отклонение</TableCell><TableCell align="right">Брак</TableCell><TableCell align="right">Доля брака</TableCell></TableRow></TableHead>
                    <TableBody>{(overview?.areas ?? []).map((item) => <TableRow key={item.area} hover>
                      <TableCell><Stack direction="row" spacing={1.2} sx={{ alignItems: 'center' }}><span className={`area-indicator ${item.area === overview?.insight?.area ? 'warning' : ''}`} />{item.area}</Stack></TableCell>
                      <TableCell align="right">{number(item.planned_qty)}</TableCell>
                      <TableCell align="right">{number(item.good_qty)}</TableCell>
                      <TableCell align="right"><span className={item.plan_deviation_percent !== null && item.plan_deviation_percent < 0 ? 'negative-value' : 'positive-value'}>{percent(item.plan_deviation_percent)}</span></TableCell>
                      <TableCell align="right">{number(item.defect_qty)}</TableCell>
                      <TableCell align="right">{percent(item.defect_rate_percent)}</TableCell>
                    </TableRow>)}</TableBody>
                  </Table></details>
                </Box>
              </CardContent>
            </Card>

            <Card className="panel table-panel">
              <CardContent sx={{ p: 0 }}>
                <ShiftBars rows={overview?.shift_areas ?? []} />
                <Box className="panel-title-row"><Box><Typography variant="h6">Смены и участки</Typography><Typography variant="body2" color="text.secondary">По возрастанию отклонения от плана</Typography></Box></Box>
                <Box sx={{ overflowX: 'auto' }}>
                  <details open className="collapsible-table"><summary>Показать / свернуть таблицу</summary><Table><TableHead><TableRow><TableCell>Дата</TableCell><TableCell>Смена</TableCell><TableCell>Участок</TableCell><TableCell align="right">План</TableCell><TableCell align="right">Факт</TableCell><TableCell align="right">Отклонение</TableCell><TableCell align="right">Брак</TableCell><TableCell align="right">Доля брака</TableCell></TableRow></TableHead>
                    <TableBody>{(overview?.shift_areas ?? []).map((row) => <TableRow key={`${row.work_date}-${row.shift}-${row.area}`} hover><TableCell>{row.work_date}</TableCell><TableCell>{row.shift}</TableCell><TableCell>{row.area}</TableCell><TableCell align="right">{number(row.planned_qty)}</TableCell><TableCell align="right">{number(row.good_qty)}</TableCell><TableCell align="right">{percent(row.plan_deviation_percent)}</TableCell><TableCell align="right">{number(row.defect_qty)}</TableCell><TableCell align="right">{percent(row.defect_rate_percent)}</TableCell></TableRow>)}</TableBody>
                  </Table></details>
                </Box>
              </CardContent>
            </Card>

            <Stack direction={{ xs: 'column', sm: 'row' }} spacing={1} sx={{ mb: 2 }}>
              <FormControl size="small" sx={{ minWidth: 160 }}>
                <Select value={reportLine} displayEmpty aria-label="Линия отчётов" onChange={(event) => { setReportLine(event.target.value); setReportMachine('') }}>
                  <MenuItem value="">Все линии</MenuItem>
                  {[...new Set((equipment?.equipment ?? []).map((item) => item.line))].map((line) => <MenuItem key={line} value={line}>{line}</MenuItem>)}
                </Select>
              </FormControl>
              <FormControl size="small" sx={{ minWidth: 160 }}>
                <Select value={reportMachine} displayEmpty aria-label="Станок отчётов" onChange={(event) => setReportMachine(event.target.value)}>
                  <MenuItem value="">Все станки</MenuItem>
                  {(equipment?.equipment ?? []).filter((item) => !reportLine || item.line === reportLine).map((item) => <MenuItem key={item.machine_code} value={item.machine_code}>{item.machine_name}</MenuItem>)}
                </Select>
              </FormControl>
            </Stack>
            <Box className="operations-grid">
              <Card className="panel table-panel">
                <CardContent sx={{ p: 0 }}>
                  <Box className="panel-title-row"><Box><Typography variant="h6">Простои</Typography><Typography variant="body2" color="text.secondary">События и причины за выбранный период</Typography></Box><Chip label={`${number(downtime?.totals.downtime_minutes ?? 0)} мин`} size="small" /></Box>
                  <Box sx={{ px: 2, pb: 2 }}>
                    <FormControl size="small">
                      <Select<number> value={minDowntime} onChange={(event) => setMinDowntime(Number(event.target.value))} aria-label="Длительность простоя">
                        <MenuItem value={0}>Все простои</MenuItem>
                        <MenuItem value={30}>Дольше 30 минут</MenuItem>
                        <MenuItem value={60}>Дольше 60 минут</MenuItem>
                      </Select>
                    </FormControl>
                  </Box>
                  <Box sx={{ overflowX: 'auto' }}>
                    <details open className="collapsible-table"><summary>Показать / свернуть таблицу</summary><Table size="medium"><TableHead><TableRow><TableCell>Участок</TableCell><TableCell>Станок</TableCell><TableCell>Причина</TableCell><TableCell>Дата</TableCell><TableCell align="right">Минуты</TableCell></TableRow></TableHead>
                      <TableBody>{(downtime?.events ?? []).filter((event) => (!reportLine || event.line === reportLine) && (!reportMachine || event.machine_code === reportMachine)).slice(0, 8).map((event, index) => <TableRow key={`${event.machine_code}-${event.starts_at}-${index}`} hover><TableCell>{event.area}</TableCell><TableCell>{event.machine_name}</TableCell><TableCell>{event.reason}</TableCell><TableCell>{new Date(event.work_date).toLocaleDateString('ru-RU')}</TableCell><TableCell align="right">{number(event.duration_minutes)}</TableCell></TableRow>)}</TableBody>
                    </Table></details>
                    {downtime?.events.length === 0 && <Box className="empty-report">За выбранный период простоев нет.</Box>}
                  </Box>
                </CardContent>
              </Card>

              <Card className="panel table-panel">
                <CardContent sx={{ p: 0 }}>
                  <Box className="panel-title-row"><Box><Typography variant="h6">Оборудование</Typography><Typography variant="body2" color="text.secondary">Загрузка и доступность станков</Typography></Box><Chip label={`${equipment?.equipment.length ?? 0} станка`} size="small" /></Box>
                  <Box sx={{ overflowX: 'auto' }}>
                    <details open className="collapsible-table"><summary>Показать / свернуть таблицу</summary><Table size="medium"><TableHead><TableRow><TableCell>Участок</TableCell><TableCell>Станок</TableCell><TableCell align="right">Загрузка</TableCell><TableCell align="right">Доступность</TableCell><TableCell align="right">Простой, мин</TableCell></TableRow></TableHead>
                      <TableBody>{(equipment?.equipment ?? []).filter((item) => (!reportLine || item.line === reportLine) && (!reportMachine || item.machine_code === reportMachine)).map((item) => <TableRow key={item.machine_code} hover><TableCell>{item.area}</TableCell><TableCell>{item.machine_name}</TableCell><TableCell align="right">{percent(item.load_percent)}</TableCell><TableCell align="right">{percent(item.availability_percent)}</TableCell><TableCell align="right">{number(item.downtime_minutes)}</TableCell></TableRow>)}</TableBody>
                    </Table></details>
                    {equipment?.equipment.length === 0 && <Box className="empty-report">Нет данных об оборудовании за выбранный период.</Box>}
                  </Box>
                </CardContent>
              </Card>
            </Box>

            <Card id="assistant" className="panel assistant-panel">
              <CardContent sx={{ p: { xs: 2, md: 3 } }}>
                <Stack direction="row" spacing={1.5} sx={{ mb: 2, alignItems: 'center' }}>
                  <Avatar sx={{ bgcolor: '#e6f1ef', color: '#247b70', width: 40, height: 40 }}>✦</Avatar>
                  <Box><Typography variant="h6">Спросите данные</Typography><Typography variant="body2" color="text.secondary">Ассистент анализирует показатели выбранного периода</Typography></Box>
                </Stack>
                <Box component="form" onSubmit={submitQuestion} className="assistant-form">
                  <TextField
                    fullWidth
                    value={question}
                    onChange={(event) => setQuestion(event.target.value)}
                    placeholder="Например: где сильнее отставание от плана за последние 5 смен?"
                    size="medium"
                    slotProps={{
                      htmlInput: { maxLength: 1000 },
                      input: {
                        endAdornment: (
                          <InputAdornment position="end">
                            <Button type="submit" variant="contained" disabled={chatLoading || !question.trim()}>
                              {chatLoading ? <CircularProgress size={20} color="inherit" /> : 'Спросить'}
                            </Button>
                          </InputAdornment>
                        ),
                      },
                    }}
                  />
                </Box>
                {previousIntent && <Button size="small" onClick={() => { setPreviousIntent(null); setChatReply(null) }}>Начать новый диалог</Button>}
                {chatError && <Alert severity="error" sx={{ mt: 2 }}>{chatError}</Alert>}
                {chatReply && <Paper variant="outlined" className="answer-card"><Typography variant="body1">{chatReply.answer}</Typography>{chatReply.intent && <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1 }}>Запрос: {({ overview: 'сводка', hourly_trend: 'почасовая динамика', downtime: 'анализ простоев', equipment: 'загрузка оборудования', comparison: 'сравнение периодов', machine_defects: 'рейтинг станков по браку', week_comparison: 'сравнение недель', diagnostics: 'диагностика отклонений', orders: 'заказы', unsupported: 'вне аналитики' })[chatReply.intent.kind]} · {chatReply.intent.last_shifts} смен{chatReply.intent.area ? ` · ${chatReply.intent.area}` : ''}</Typography>}</Paper>}
                {chatReply?.intent?.kind === 'downtime' && chatReply.intent.min_downtime_minutes > 0 && (
                  <Typography variant="caption">Длительность больше {number(chatReply.intent.min_downtime_minutes)} мин</Typography>
                )}
                {chatReply && <ReportResult reply={chatReply} />}
                {chatReply?.intent?.kind === 'week_comparison' && chatReply.result && 'changes' in chatReply.result && 'current' in chatReply.result && (
                  <Box sx={{ mt: 2 }}>
                    {chatReply.result.current && chatReply.result.previous ? (
                      <>
                        <Typography variant="body2" color="text.secondary">
                          {chatReply.result.previous.from} — {chatReply.result.previous.to} / {chatReply.result.current.from} — {chatReply.result.current.to}
                        </Typography>
                        <details open className="collapsible-table"><summary>Показать / свернуть таблицу</summary><Table><TableHead><TableRow><TableCell>Показатель</TableCell><TableCell align="right">Прошлая неделя</TableCell><TableCell align="right">Текущая неделя</TableCell></TableRow></TableHead>
                          <TableBody>{([['План', 'planned_qty'], ['Выпуск', 'good_qty'], ['Брак', 'defect_qty']] as const).map(([label, key]) => (
                            <TableRow key={key}><TableCell>{label}</TableCell><TableCell align="right">{number(chatReply.result && 'previous' in chatReply.result ? chatReply.result.previous?.totals[key] ?? 0 : 0)}</TableCell><TableCell align="right">{number(chatReply.result && 'current' in chatReply.result ? chatReply.result.current?.totals[key] ?? 0 : 0)}</TableCell></TableRow>
                          ))}</TableBody>
                        </Table></details>
                      </>
                    ) : <Typography>Нет данных для сравнения.</Typography>}
                  </Box>
                )}
                {chatReply?.intent?.kind === 'machine_defects' && chatReply.result && 'machines' in chatReply.result && (
                  <Box sx={{ overflowX: 'auto', mt: 2 }}>
                    <details open className="collapsible-table"><summary>Показать / свернуть таблицу</summary><Table><TableHead><TableRow><TableCell>Станок</TableCell><TableCell>Участок</TableCell><TableCell align="right">Брак</TableCell><TableCell align="right">Доля брака</TableCell></TableRow></TableHead>
                      <TableBody>{chatReply.result.machines.map((machine) => <TableRow key={machine.machine_code}><TableCell>{machine.machine_name}</TableCell><TableCell>{machine.area}</TableCell><TableCell align="right">{number(machine.defect_qty)}</TableCell><TableCell align="right">{percent(machine.defect_rate_percent)}</TableCell></TableRow>)}</TableBody>
                    </Table></details>
                  </Box>
                )}
              </CardContent>
            </Card>
            <Typography className="footnote">Аналитика рассчитывается на основе данных производственной системы. Языковая модель формулирует запрос и поясняет результат.</Typography>
          </>}
        </Box>
      </Box>
    </Box>
  )
}

export default Dashboard

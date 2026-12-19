export type AreaMetric = {
  area: string
  planned_qty: number
  good_qty: number
  defect_qty: number
  plan_deviation_percent: number | null
  defect_rate_percent: number | null
}

export type Metrics = Omit<AreaMetric, 'area'>

export type Overview = {
  period: {
    requested_shifts: number
    included_shifts: number
    from: string | null
    to: string | null
  }
  totals: Metrics
  areas: AreaMetric[]
  shift_areas: (AreaMetric & { shift: number; work_date: string })[]
  recommendations: { area: string; metric: 'plan_deviation_percent' | 'defect_rate_percent'; value: number; action: string }[]
  insight: {
    type: string
    area: string
    plan_deviation_percent: number
  } | null
  data_source: string
}

export type HourlyPoint = {
  work_date: string
  shift_number: number
  hour_start: string
  area: string
  planned_qty: number
  good_qty: number
  defect_qty: number
}

export type HourlyTrend = {
  last_shifts: number
  area: string | null
  points: HourlyPoint[]
}

export type DowntimeReport = {
  period: Overview['period']
  totals: { downtime_minutes: number; event_count: number }
  areas: { area: string; downtime_minutes: number; event_count: number }[]
  events: {
    work_date: string
    shift_number: number
    area: string
    line: string
    machine_code: string
    machine_name: string
    reason: string
    starts_at: string
    ends_at: string
    duration_minutes: number
  }[]
}

export type EquipmentReport = {
  period: Overview['period']
  equipment: {
    area: string
    line: string
    machine_code: string
    machine_name: string
    available_minutes: number
    runtime_minutes: number
    downtime_minutes: number
    load_percent: number | null
    availability_percent: number | null
  }[]
}

export type Comparison = {
  current: Overview['period'] & { totals: Metrics }
  previous: Overview['period'] & { totals: Metrics }
  comparable: boolean
  changes: Record<string, number | null>
}

export type MachineDefectRanking = {
  requested_shifts: number
  machines: { machine_code: string; machine_name: string; area: string; good_qty: number; defect_qty: number; defect_rate_percent: number }[]
}

export type WeekComparison = {
  current: { from: string; to: string; included_shifts: number; totals: Metrics } | null
  previous: { from: string; to: string; included_shifts: number; totals: Metrics } | null
  changes: Record<string, number | null>
}

export type Diagnostics = {
  diagnostics: { area: string; plan_deviation_percent: number; downtime_reasons: { reason: string; minutes: number }[]; defect_reasons: { reason: string; quantity: number }[]; defect_rate_percent: number | null; action: string }[]
}

export type ChatReply = {
  answer: string
  intent: {
    kind: 'overview' | 'hourly_trend' | 'downtime' | 'equipment' | 'comparison' | 'machine_defects' | 'week_comparison' | 'diagnostics' | 'orders' | 'unsupported'
    last_shifts: number
    shift_type: 'day' | 'night' | null
    min_downtime_minutes: number
    area: string | null
    needs_clarification: boolean
    clarification_question: string | null
  } | null
  result: { orders: { order_number: string; status: string; good_qty: number }[] } | Overview | HourlyTrend | DowntimeReport | EquipmentReport | Comparison | MachineDefectRanking | WeekComparison | Diagnostics | null
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  })
  if (!response.ok) {
    const payload = await response.json().catch(() => null)
    const detail = typeof payload?.detail === 'string' ? payload.detail : 'Не удалось получить данные'
    throw new Error(detail)
  }
  return response.json() as Promise<T>
}

function scopeQuery(line = '', machine = ''): string {
  const query = new URLSearchParams()
  if (line) query.set('line', line)
  if (machine) query.set('machine', machine)
  return query.size ? '&' + query.toString() : ''
}

export const api = {
  overview: (shifts: number, shiftType = '', line = '', machine = '') => request<Overview>(`/api/v1/analytics/overview?last_shifts=${shifts}${shiftType ? `&shift_type=${shiftType}` : ''}${scopeQuery(line, machine)}`),
  trend: (shifts: number, area: string, shiftType = '', line = '', machine = '') => {
    const query = new URLSearchParams({ last_shifts: String(shifts) })
    if (area) query.set('area', area)
    if (shiftType) query.set('shift_type', shiftType)
    if (line) query.set('line', line)
    if (machine) query.set('machine', machine)
    return request<HourlyTrend>(`/api/v1/analytics/hourly-trend?${query}`)
  },
  downtime: (shifts: number, minMinutes = 0, shiftType = '', line = '', machine = '') => request<DowntimeReport>(`/api/v1/analytics/downtime?last_shifts=${shifts}&min_minutes=${minMinutes}${shiftType ? `&shift_type=${shiftType}` : ''}${scopeQuery(line, machine)}`),
  equipment: (shifts: number, shiftType = '', line = '', machine = '') => request<EquipmentReport>(`/api/v1/analytics/equipment?last_shifts=${shifts}${shiftType ? `&shift_type=${shiftType}` : ''}${scopeQuery(line, machine)}`),
  diagnostics: (shifts: number, shiftType = '', line = '', machine = '') => request<Diagnostics>(`/api/v1/analytics/diagnostics?last_shifts=${shifts}${shiftType ? `&shift_type=${shiftType}` : ''}${scopeQuery(line, machine)}`),
  comparison: (shifts: number, shiftType = '', line = '', machine = '') => request<Comparison>(`/api/v1/analytics/comparison?last_shifts=${shifts}${shiftType ? `&shift_type=${shiftType}` : ''}${scopeQuery(line, machine)}`),
  ask: (message: string, previousIntent: ChatReply['intent'] = null) =>
    request<ChatReply>('/api/v1/chat/query', {
      method: 'POST',
      body: JSON.stringify({ message, previous_intent: previousIntent }),
    }),
}

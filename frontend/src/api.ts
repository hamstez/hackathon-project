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

export type ChatReply = {
  answer: string
  intent: {
    kind: 'overview' | 'hourly_trend' | 'downtime' | 'equipment' | 'unsupported'
    last_shifts: number
    area: string | null
    needs_clarification: boolean
    clarification_question: string | null
  } | null
  result: Overview | HourlyTrend | null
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

export const api = {
  overview: (shifts: number) => request<Overview>(`/api/v1/analytics/overview?last_shifts=${shifts}`),
  trend: (shifts: number, area: string) => {
    const query = new URLSearchParams({ last_shifts: String(shifts) })
    if (area) query.set('area', area)
    return request<HourlyTrend>(`/api/v1/analytics/hourly-trend?${query}`)
  },
  ask: (message: string) =>
    request<ChatReply>('/api/v1/chat/query', {
      method: 'POST',
      body: JSON.stringify({ message }),
    }),
}

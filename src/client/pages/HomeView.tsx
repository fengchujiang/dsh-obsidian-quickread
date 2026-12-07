import { useEffect, useRef, useState } from 'react'
import { apiGet, apiPost, apiPut } from '../api'
import { LinksCard } from '../links/LinksCard'
import { KnowledgeCard } from '../knowledge/KnowledgeCard'
import { DataviewCard } from '../dataview/DataviewCard'
import { PomodoroCard } from '../pomodoro/PomodoroCard'

function pad(n: number): string {
  return n < 10 ? `0${n}` : String(n)
}
const WEEKDAYS = ['日', '一', '二', '三', '四', '五', '六']
const LUNAR_DAYS = ['初一', '初二', '初三', '初四', '初五', '初六', '初七', '初八', '初九', '初十',
  '十一', '十二', '十三', '十四', '十五', '十六', '十七', '十八', '十九', '二十',
  '廿一', '廿二', '廿三', '廿四', '廿五', '廿六', '廿七', '廿八', '廿九', '三十']
const LUNAR_MONTHS = ['正月', '二月', '三月', '四月', '五月', '六月',
  '七月', '八月', '九月', '十月', '冬月', '腊月']

/**
 * 农历换算（1900–2100，查表法）。
 * 数据：每年一个 16 进制数——低 4 位=闰月月份（0 表示无闰月），
 * 中间 12/13 位=各月大小（1=大月30天），最高位=闰月是否大月。
 */
const LUNAR_INFO = [
  0x04bd8, 0x04ae0, 0x0a570, 0x054d5, 0x0d260, 0x0d950, 0x16554, 0x056a0, 0x09ad0, 0x055d2,
  0x04ae0, 0x0a5b6, 0x0a4d0, 0x0d250, 0x1d255, 0x0b540, 0x0d6a0, 0x0ada2, 0x095b0, 0x14977,
  0x04970, 0x0a4b0, 0x0b4b5, 0x06a50, 0x06d40, 0x1ab54, 0x02b60, 0x09570, 0x052f2, 0x04970,
  0x06566, 0x0d4a0, 0x0ea50, 0x06e95, 0x05ad0, 0x02b60, 0x186e3, 0x092e0, 0x1c8d7, 0x0c950,
  0x0d4a0, 0x1d8a6, 0x0b550, 0x056a0, 0x1a5b4, 0x025d0, 0x092d0, 0x0d2b2, 0x0a950, 0x0b557,
  0x06ca0, 0x0b550, 0x15355, 0x04da0, 0x0a5b0, 0x14573, 0x052b0, 0x0a9a8, 0x0e950, 0x06aa0,
  0x0aea6, 0x0ab50, 0x04b60, 0x0aae4, 0x0a570, 0x05260, 0x0f263, 0x0d950, 0x05b57, 0x056a0,
  0x096d0, 0x04dd5, 0x04ad0, 0x0a4d0, 0x0d4d4, 0x0d250, 0x0d558, 0x0b540, 0x0b5a0, 0x195a6,
  0x095b0, 0x049b0, 0x0a974, 0x0a4b0, 0x0b27a, 0x06a50, 0x06d40, 0x0af46, 0x0ab60, 0x09570,
  0x04af5, 0x04970, 0x064b0, 0x074a3, 0x0ea50, 0x06b58, 0x05ac0, 0x0ab60, 0x096d5, 0x092e0,
  0x0c960, 0x0d954, 0x0d4a0, 0x0da50, 0x07552, 0x056a0, 0x0abb7, 0x025d0, 0x092d0, 0x0cab5,
  0x0a950, 0x0b4a0, 0x0baa4, 0x0ad50, 0x055d9, 0x04ba0, 0x0a5b0, 0x15176, 0x052b0, 0x0a930,
  0x07954, 0x06aa0, 0x0ad50, 0x05b52, 0x04b60, 0x0a6e6, 0x0a4e0, 0x0d260, 0x0ea65, 0x0d530,
  0x05aa0, 0x076a3, 0x096d0, 0x04afb, 0x04ad0, 0x0a4d0, 0x1d0b6, 0x0d250, 0x0d520, 0x0dd45,
  0x0b5a0, 0x056d0, 0x055b2, 0x049b0, 0x0a577, 0x0a4b0, 0x0aa50, 0x1b255, 0x06d20, 0x0ada0,
  0x14b63, 0x09370, 0x049f8, 0x04970, 0x064b0, 0x168a6, 0x0ea50, 0x06b20, 0x1a6c4, 0x0aae0,
  0x0a2e0, 0x0d2e3, 0x0c960, 0x0d557, 0x0d4a0, 0x0da50, 0x05d55, 0x056a0, 0x0a6d0, 0x055d4,
  0x052d0, 0x0a9b8, 0x0a950, 0x0b4a0, 0x0b6a6, 0x0ad50, 0x055a0, 0x0aba4, 0x0a5b0, 0x052b0,
  0x0b273, 0x06930, 0x07337, 0x06aa0, 0x0ad50, 0x14b55, 0x04b60, 0x0a570, 0x054e4, 0x0d160,
  0x0e968, 0x0d520, 0x0daa0, 0x16aa6, 0x056d0, 0x04ae0, 0x0a9d4, 0x0a2d0, 0x0d150, 0x0f252,
  0x0d520,
]

function lunarYearDays(y: number): number {
  let sum = 348
  for (let i = 0x8000; i > 0x8; i >>= 1) sum += (LUNAR_INFO[y - 1900] & i) ? 1 : 0
  return sum + leapDays(y)
}
function leapMonth(y: number): number {
  return LUNAR_INFO[y - 1900] & 0xf
}
function leapDays(y: number): number {
  if (leapMonth(y)) return (LUNAR_INFO[y - 1900] & 0x10000) ? 30 : 29
  return 0
}
function monthDays(y: number, m: number): number {
  return (LUNAR_INFO[y - 1900] & (0x10000 >> m)) ? 30 : 29
}

/** 公历 → 农历（返回如「九月廿五」）。范围外返回空串。 */
function toLunar(date: Date): string {
  let offset = Math.floor((Date.UTC(date.getFullYear(), date.getMonth(), date.getDate())
    - Date.UTC(1900, 0, 31)) / 86400000)
  if (offset < 0) return ''
  let year = 1900
  while (year < 2101 && offset >= lunarYearDays(year)) {
    offset -= lunarYearDays(year)
    year += 1
  }
  if (year > 2100) return ''
  const leap = leapMonth(year)
  let isLeap = false
  let month = 1
  while (month < 13 && offset >= (isLeap ? leapDays(year) : monthDays(year, month))) {
    offset -= isLeap ? leapDays(year) : monthDays(year, month)
    if (!isLeap && leap === month) { isLeap = true } else {
      if (isLeap) isLeap = false
      month += 1
    }
  }
  if (leap === month && !isLeap && offset >= leapDays(year)) {
    offset -= leapDays(year)
    isLeap = true
  }
  const dayName = LUNAR_DAYS[offset] || ''
  const monthName = (isLeap ? '闰' : '') + (LUNAR_MONTHS[month - 1] || '')
  return `${monthName}${dayName}`
}

function useClock(): Date {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 1000)
    return () => clearInterval(timer)
  }, [])
  return now
}

/** 时间 / 日期 / 农历 / 地区 hero（时间最大化靠左，右侧三行信息）。 */
function TimeHero({ city, onCityChange }: {
  city: string
  onCityChange: (city: string) => void
}) {
  const now = useClock()
  const lunar = toLunar(now)
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState('')
  const [matches, setMatches] = useState<string[]>([])
  const [checking, setChecking] = useState(false)
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (editing) inputRef.current?.focus()
  }, [editing])

  /** 模糊查找城市：GET /weather/search 返回候选（0..N 条）。 */
  const searchCity = async (kw: string) => {
    setDraft(kw)
    if (kw.trim().length < 1) {
      setMatches([])
      return
    }
    setChecking(true)
    try {
      const r = await apiGet<{ matches: { name: string; label: string }[] }>(
        `/weather/search?q=${encodeURIComponent(kw.trim())}`)
      setMatches((r.matches || []).map((m) => m.name))
    } catch {
      setMatches([])
    } finally {
      setChecking(false)
    }
  }

  /** 确认城市：写入设置并通知天气卡刷新。 */
  const commitCity = async (name: string) => {
    const value = name.trim()
    if (!value) return
    setEditing(false)
    setMatches([])
    try {
      await apiPut('/settings', { values: { 'weather.city': value } })
    } catch { /* 保存失败也不阻断，天气会用旧值 */ }
    onCityChange(value)
  }

  return (
    <section className="pkw-hero-time">
      <div className="pkw-hero-time-clock">
        {pad(now.getHours())}:{pad(now.getMinutes())}
        <span className="pkw-hero-time-sec">:{pad(now.getSeconds())}</span>
      </div>

      <div className="pkw-hero-time-side">
        <div className="pkw-hero-time-date">
          <span>{now.getFullYear()}年{now.getMonth() + 1}月{now.getDate()}日</span>
          <span className="pkw-hero-time-week">星期{WEEKDAYS[now.getDay()]}</span>
          <span className="pkw-hero-time-lunar">{lunar || '—'}</span>
        </div>

        {editing ? (
          <div className="pkw-hero-city-edit">
            <input
              ref={inputRef}
              className="pkw-hero-city-input"
              value={draft}
              placeholder="输入城市名，如 上海"
              onChange={(e) => void searchCity(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') void commitCity(matches[0] || draft)
                if (e.key === 'Escape') { setEditing(false); setMatches([]) }
              }}
              onBlur={() => {
                // 延迟关闭，允许点击候选
                setTimeout(() => { setEditing(false); setMatches([]) }, 180)
              }}
            />
            {checking ? <span className="pkw-hero-city-hint">查找中…</span> : null}
            {matches.length > 0 ? (
              <div className="pkw-hero-city-matches">
                {matches.map((m) => (
                  <button key={m} type="button" className="pkw-hero-city-item"
                    onMouseDown={(e) => e.preventDefault()}
                    onClick={() => void commitCity(m)}>
                    {m}
                  </button>
                ))}
              </div>
            ) : null}
          </div>
        ) : (
          <button type="button" className="pkw-hero-city"
            title="点击修改城市（支持模糊查找）"
            onClick={() => { setDraft(city || ''); setEditing(true) }}>
            <span className="pkw-hero-city-icon">📍</span>
            <span className="pkw-hero-city-name">{city || '未设置城市'}</span>
            <span className="pkw-hero-city-pen">✎</span>
          </button>
        )}
      </div>
    </section>
  )
}

interface WeatherData {
  city: string
  region: string
  unit: string
  unit_symbol: string
  now: { temp: number; feels_like: number; humidity: number; wind: number; desc: string; icon: string }
  forecast: { date: string; weekday: string; desc: string; icon: string; temp_max: number; temp_min: number; pop: number }[]
  cached: boolean
  stale: boolean
  error?: string
}

/**
 * 天气动画层（墨迹天气风格，纯 CSS 实现，无图片/无第三方库）。
 *
 * 按「今天」的天气类型渲染不同元素：
 * - clear / mainly-clear：太阳 + 旋转光芒（+ 少量云）
 * - partly-cloudy：太阳 + 云
 * - overcast / fog：多层云 / 横向雾带
 * - drizzle / rain：云 + 雨丝
 * - snow：云 + 雪花
 * - thunder：云 + 雨丝 + 闪光
 *
 * 全部动画由 CSS `@keyframes` 驱动（见 styles.css 的 .pkw-wx-* 段），
 * 并且遵守 `prefers-reduced-motion`（用户关闭动效时静止）。
 * `pointer-events: none` 保证不挡刷新按钮与文字。
 */
function WeatherAnim({ kind }: { kind: string }) {
  const isSunny = kind === 'clear' || kind === 'mainly-clear'
  const isPartly = kind === 'partly-cloudy'
  const isCloudy = kind === 'overcast' || kind === 'fog'
  const isRain = kind === 'drizzle' || kind === 'rain'
  const isSnow = kind === 'snow' || kind === 'snow-showers'
  const isThunder = kind === 'thunder'

  // 云：晴天少而淡，阴天多而厚
  const cloudCount = isSunny ? 1 : isPartly ? 2 : 3
  const clouds = Array.from({ length: cloudCount }, (_, i) => {
    const size = [46, 34, 26][i] || 30
    const top = [8, 44, 62][i] ?? 20
    const right = [10, 52, 30][i] ?? 20
    const dur = [26, 34, 21][i] ?? 28
    const delay = [-4, -13, -8][i] ?? 0
    return { size, top, right, dur, delay, i }
  })

  const drops = Array.from({ length: 26 }, (_, i) => ({
    left: 1 + i * 3.8,
    dur: 0.95 + (i % 5) * 0.14,
    delay: -(i * 0.075),
  }))
  const flakes = Array.from({ length: 18 }, (_, i) => ({
    left: 2 + i * 5.4,
    dur: 4.0 + (i % 4) * 0.95,
    delay: -(i * 0.32),
    size: 5 + (i % 3),
  }))
  const fogs = [
    { top: '26%', dur: '7.5s', delay: '0s' },
    { top: '48%', dur: '9.5s', delay: '-2s' },
    { top: '68%', dur: '6.5s', delay: '-4s' },
  ]

  return (
    <div className="pkw-wx" aria-hidden="true">
      {isSunny || isPartly ? (
        <>
          <span className="pkw-wx-sun" />
          <span className="pkw-wx-rays" />
        </>
      ) : null}

      {clouds.map((c) => (
        <span
          key={`c${c.i}`}
          className="pkw-wx-cloud"
          style={{
            width: c.size,
            height: c.size * 0.56,
            top: `${c.top}%`,
            right: `${c.right}%`,
            animationDuration: `${c.dur}s`,
            animationDelay: `${c.delay}s`,
          }}
        />
      ))}

      {(isRain || isThunder) && drops.map((d, i) => (
        <span
          key={`d${i}`}
          className="pkw-wx-drop"
          style={{
            left: `${d.left}%`,
            animationDuration: `${d.dur}s`,
            animationDelay: `${d.delay}s`,
          }}
        />
      ))}

      {isSnow && flakes.map((f, i) => (
        <span
          key={`f${i}`}
          className="pkw-wx-flake"
          style={{
            left: `${f.left}%`,
            width: f.size,
            height: f.size,
            animationDuration: `${f.dur}s`,
            animationDelay: `${f.delay}s`,
          }}
        />
      ))}

      {(isCloudy || kind === 'fog') && fogs.map((f, i) => (
        <span
          key={`g${i}`}
          className="pkw-wx-fog"
          style={{ top: f.top, animationDuration: f.dur, animationDelay: f.delay }}
        />
      ))}

      {isThunder ? <span className="pkw-wx-flash" /> : null}
    </div>
  )
}

/** 天气 hero：只显示 6 天预报（今天 + 未来 5 天），每列左右布局「日期 | 描述+温度」。 */
function WeatherHero({ city, onCity }: {
  city: string
  onCity?: (city: string) => void
}) {
  const [data, setData] = useState<WeatherData | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  // 记录「已按哪个城市拉取过」，避免后端回写城市名后又触发一次刷新（重复请求）
  const lastCityRef = useRef<string | null>(null)

  const load = async (force = false) => {
    setLoading(true)
    setError(null)
    try {
      const r = force
        ? await apiPost<WeatherData>('/weather/refresh')
        : await apiGet<WeatherData>('/weather/now')
      setData(r)
      lastCityRef.current = r.city
      onCity?.(r.city)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setLoading(false)
    }
  }

  // city 变化（用户手动切换城市）→ 强制刷新天气。
  // 只有当 city 与「上次拉取用的城市」不同才刷新，防止后端回写导致的自激循环。
  useEffect(() => {
    if (city && city === lastCityRef.current) return
    void load(!!city)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [city])

  useEffect(() => {
    const t = setInterval(() => void load(), 30 * 60 * 1000)  // 30 分钟自动刷新
    return () => clearInterval(t)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // 今天（forecast[0]）的天气类型 → 驱动动画层与背景色调
  const wxKind = data?.forecast?.[0]?.icon || 'partly-cloudy'

  return (
    <section className="pkw-hero-weather" data-wx={wxKind}>
      <WeatherAnim kind={wxKind} />
      <button type="button" className="pkw-weather-refresh" onClick={() => void load(true)}
        disabled={loading} title="刷新天气">
        {loading ? '…' : '↻'}
      </button>

      {error ? (
        <div className="pkw-weather-empty">
          <span>天气获取失败</span>
          <button type="button" className="pkw-btn subtle sm" onClick={() => void load(true)}>重试</button>
        </div>
      ) : data ? (
        <div className="pkw-weather-row">
          {data.forecast.slice(0, 6).map((d, i) => (
            <div key={d.date} className="pkw-weather-col"
              title={`${d.date} ${d.desc} ${Math.round(d.temp_max)}°/${Math.round(d.temp_min)}°`}>
              <span className="pkw-weather-name">{i === 0 ? '今天' : d.weekday.replace('周', '')}</span>
              <span className="pkw-weather-info">
                <span className="pkw-weather-desc">{d.desc}</span>
                <span className="pkw-weather-temp">
                  {Math.round(d.temp_max)}°/{Math.round(d.temp_min)}°
                </span>
              </span>
            </div>
          ))}
        </div>
      ) : (
        <div className="pkw-weather-empty">正在获取天气…</div>
      )}
    </section>
  )
}

/** Dashboard 首页：无左侧菜单，hero + 四卡平铺（严格对齐 docs/ui-spec.md）。 */
export function HomeView() {
  // 城市初值从设置读取（否则重启后回到空白，用户需重新输入）
  const [city, setCity] = useState('')
  const [cityLoaded, setCityLoaded] = useState(false)

  useEffect(() => {
    void (async () => {
      try {
        const r = await apiGet<{ values: Record<string, unknown> }>('/settings')
        const saved = String(r.values?.['weather.city'] ?? '').trim()
        if (saved) setCity(saved)
      } catch { /* 后端未就绪时保持空，天气卡会回填 */ }
      setCityLoaded(true)
    })()
  }, [])

  return (
    <div className="pkw-home">
      <div className="pkw-hero">
        <TimeHero city={city} onCityChange={setCity} />
        {/* cityLoaded 之前不传 city，避免「用空值强制刷新」覆盖已保存城市 */}
        <WeatherHero city={cityLoaded ? city : ''} onCity={setCity} />
      </div>
      <div className="pkw-home-grid">
        <LinksCard />
        <KnowledgeCard />
        <DataviewCard />
        <PomodoroCard />
      </div>
    </div>
  )
}

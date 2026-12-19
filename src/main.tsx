import { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  AudioLines,
  ArrowUp,
  GitFork,
  Globe2,
  Layers3,
  Focus,
  Settings2,
  X,
  LoaderCircle,
  Plus,
  Play,
  Pause,
  Square,
  RotateCcw,
  ChevronRight,
  FileBox,
  MapPin,
  Users,
  CalendarDays,
  Wallet,
  ArrowRight,
  Terminal,
  Clock4,
  Zap,
} from 'lucide-react'
import { api } from './api'
import { Graph, roles } from './Graph'
import { Results, SourceViewer } from './Results'
import {
  type Brief,
  type Run,
  type Role,
  type Version,
  initial,
  defaultPrompt,
  status,
  changes,
  money,
  isNewer,
} from './model'
import './style.css'
import './panels.css'

const tabs = [
  ['任务编排', GitFork],
  ['调研证据', Globe2],
  ['成果交付', Layers3],
] as const
const storageKey = 'a1-active-session'
const getTime = (value: string) => value.slice(11, 19)
function Log({
  v,
  chosen,
  unselect,
  jump,
}: {
  v?: Version
  chosen?: Role
  unselect: () => void
  jump: (id: string) => void
}) {
  const logs =
    v?.events
      .filter((x) => !chosen || x.role === chosen)
      .slice()
      .reverse() || []
  const active = chosen ? roles[chosen] : undefined
  return (
    <section className="log panel">
      <h3>
        <Terminal size={16} /> {active ? active.name + ' · 实际活动' : '行动日志'}
        {chosen ? (
          <button onClick={unselect} aria-label="查看所有日志">
            <X size={16} />
          </button>
        ) : (
          <span className="mono">{String(logs.length).padStart(2, '0')}</span>
        )}
      </h3>
      {active && (
        <div className="roleBrief">
          <active.icon size={17} />
          {active.tool}
        </div>
      )}
      <div className="logBody">
        {!logs.length && (
          <div className="standby">
            <div className="radar">
              <span />
              <i />
            </div>
            <b>{chosen ? '此节点尚未执行' : '等待发布任务'}</b>
            <p>
              {chosen
                ? '角色启动后，这里会列出工具调用与实际结果。'
                : '下达指令后，在这里跟踪每个智能体的检索、取证与决策。'}
            </p>
          </div>
        )}
        {logs.map((l) => (
          <div key={l.seq} className={'entry ' + l.state}>
            <small>{getTime(l.time)}</small>
            <b>{roles[l.role].name}</b>
            <p>{l.text}</p>
          </div>
        ))}
      </div>
      {!!v?.sources.length && (
        <button className="latest" onClick={() => jump(v.sources.at(-1)!.id)}>
          <Globe2 size={16} /> 已核验 {v.sources.length} 个来源
          <ChevronRight size={16} />
        </button>
      )}
    </section>
  )
}

function App() {
  const [run, setRun] = useState<Run | null>(null),
    [tab, setTab] = useState(0),
    [selected, setSelected] = useState(0)
  const [brief, setBrief] = useState<Brief | undefined>(),
    [input, setInput] = useState(defaultPrompt),
    [busy, setBusy] = useState(false)
  const [error, setError] = useState(''),
    [model, setModel] = useState(''),
    [chosen, setChosen] = useState<Role>(),
    [evidence, setEvidence] = useState('')
  const [manual, setManual] = useState(false),
    [fallback, setFallback] = useState(false)
  const request = useRef(0)
  const v = run?.versions[selected - 1] || run?.versions.at(-1),
    latest = run?.versions.at(-1)
  const active = run?.status === 'running' || run?.status === 'paused',
    base = v?.brief || initial
  const go = (id: string) => {
    setEvidence(id)
    setTab(1)
  }
  const remember = (r: Run) => {
    localStorage.setItem(storageKey, r.id)
    setRun((old) => (isNewer(old, r) ? r : old))
  }
  const complain = (e: unknown) => setError(e instanceof Error ? e.message : '操作失败，请重试')
  useEffect(() => {
    api<{ model: string; configured: boolean }>('health')
      .then((h) => setModel(h.configured ? h.model : '未配置模型'))
      .catch(complain)
    const saved = localStorage.getItem(storageKey)
    if (saved)
      api<Run>('runs/' + saved)
        .then((r) => {
          remember(r)
          setInput('')
        })
        .catch(() => localStorage.removeItem(storageKey))
  }, [])
  useEffect(() => {
    if (!active || !run) return
    const events = new EventSource('/api/runs/' + run.id + '/events?after=' + run.seq)
    events.onmessage = (e) => {
      const next = JSON.parse(e.data) as Run
      remember(next)
    }
    events.onerror = () => {
      api<Run>('runs/' + run.id)
        .then((next) => {
          if (next.status !== 'running' && next.status !== 'paused') events.close()
          remember(next)
        })
        .catch(() => setError('正在重新连接任务服务…'))
    }
    return () => events.close()
  }, [active, run?.id, run?.revision])
  useEffect(() => {
    const escape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setBrief(undefined)
        setError('')
      }
    }
    addEventListener('keydown', escape)
    return () => removeEventListener('keydown', escape)
  }, [])
  async function parse() {
    if (!input.trim() || busy) return
    const id = ++request.current
    setBusy(true)
    setError('')
    setManual(false)
    try {
      const reply = await api<{ brief: Brief; mode: string }>('interpret', { text: input, id: run?.id })
      if (id === request.current) {
        setBrief(reply.brief)
        setFallback(reply.mode !== 'model')
      }
    } catch (e) {
      complain(e)
    } finally {
      setBusy(false)
    }
  }
  async function submit(action: string, next?: Brief) {
    if (busy) return
    setBusy(true)
    setError('')
    try {
      const r = run
        ? await api<Run>('runs/' + run.id + '/commands', { action, brief: next, revision: run.revision })
        : await api<Run>('runs', next)
      remember(r)
      setBrief(undefined)
      setSelected(0)
      if (next || action === 'retry') {
        setTab(0)
        setChosen(undefined)
        setEvidence('')
        setInput('')
      }
    } catch (e) {
      complain(e)
    } finally {
      setBusy(false)
    }
  }
  function clear() {
    request.current++
    localStorage.removeItem(storageKey)
    setRun(null)
    setTab(0)
    setSelected(0)
    setInput(defaultPrompt)
    setError('')
    setChosen(undefined)
    setEvidence('')
  }
  const diffs = brief && latest ? changes(latest.brief, brief) : []
  return (
    <>
      <header>
        <div className="brand">
          <span>
            <AudioLines size={25} />
          </span>
          <div>
            弦光 <b>ONE</b>
            <small>MISSION CONTROL</small>
          </div>
        </div>
        <nav>
          {tabs.map(([label, Icon], i) => (
            <button key={label} onClick={() => setTab(i)} className={tab === i ? 'current' : ''}>
              <Icon size={16} />
              {label}
              {i === 1 && v?.sources.length ? <em>{v.sources.length}</em> : null}
            </button>
          ))}
        </nav>
        <div className="rightTop">
          <span className="model">
            <i />
            {model || '连接服务中'}
          </span>
          <button
            title="切换全屏"
            aria-label="切换全屏"
            onClick={() =>
              document.fullscreenElement
                ? document.exitFullscreen()
                : document.documentElement.requestFullscreen()
            }
          >
            <Focus size={19} />
          </button>
        </div>
      </header>
      <main>
        <section className="titleBar">
          <div>
            <div className="eyebrow">
              <span className="square" /> 现场任务 <span className="sep">/</span>{' '}
              {run ? 'MC–' + run.id.slice(0, 6).toUpperCase() : '新建任务'}
            </div>
            <div className="titleLine">
              <h1>{base.subject}</h1>
              <span className={'badge ' + (v?.status || '')}>{v ? status[v.status] : '等待启动'}</span>
            </div>
          </div>
          <div className="tools">
            {run && (
              <select
                aria-label="切换方案版本"
                value={v?.revision}
                onChange={(e) => {
                  setSelected(+e.target.value === run.revision ? 0 : +e.target.value)
                  setEvidence('')
                }}
              >
                {run.versions.map((x) => (
                  <option key={x.revision} value={x.revision}>
                    V{x.revision} {x.revision === run.revision ? '当前版' : '历史版'}
                  </option>
                ))}
              </select>
            )}
            {active ? (
              <>
                <button
                  disabled={busy}
                  onClick={() => submit(run.status === 'paused' ? 'resume' : 'pause')}
                >
                  {run.status === 'paused' ? <Play size={15} /> : <Pause size={15} />}{' '}
                  {run.status === 'paused' ? '继续' : '暂停'}
                </button>
                <button disabled={busy} title="停止任务" onClick={() => submit('stop')}>
                  <Square size={14} />
                  停止
                </button>
              </>
            ) : (
              run && (
                <>
                  <button disabled={busy} onClick={() => submit('retry')}>
                    <RotateCcw size={14} />
                    重新调研
                  </button>
                  <button onClick={clear}>
                    <Plus size={16} />
                    新任务
                  </button>
                </>
              )
            )}
            {v && !active && tab !== 2 && (
              <button className="primary" onClick={() => setTab(2)}>
                <FileBox size={16} />
                查看成果
              </button>
            )}
          </div>
        </section>
        <section className="context">
          <span>
            <MapPin />
            {base.city}
          </span>
          <span>
            <Users />
            {base.guests} 人
          </span>
          <span>
            <Wallet />
            {money(base.budget * 100)}
          </span>
          <span>
            <CalendarDays />
            {base.date}
          </span>
          <span>
            <Clock4 />
            {base.hours}
          </span>
          <button
            onClick={() => {
              setBrief({ ...(latest?.brief || initial) })
              setManual(true)
              setFallback(false)
            }}
            disabled={busy}
          >
            <Settings2 />
            调整条件
          </button>
        </section>
        {tab === 0 ? (
          <div className="layout">
            <Graph v={v} chosen={chosen} select={(r) => setChosen(chosen === r ? undefined : r)} />
            <Log v={v} chosen={chosen} unselect={() => setChosen(undefined)} jump={go} />
          </div>
        ) : run && v ? (
          tab === 1 ? (
            <SourceViewer v={v} chosen={evidence} onChoose={setEvidence} />
          ) : (
            <Results v={v} run={run} jump={go} />
          )
        ) : (
          <section className="panel empty">
            <FileBox size={40} />
            <h2>还没有{tab === 1 ? '调研证据' : '交付物'}</h2>
            <p>请先发布任务，等待智能体执行。</p>
            <button className="primary" onClick={() => setTab(0)}>
              返回任务编排
            </button>
          </section>
        )}
        {tab === 0 && (
          <section className="composer panel">
            <div className="promptTag">
              <Zap size={16} /> {run ? '追加指令' : '任务指令'}
              <small>ENTER ↵</small>
            </div>
            <textarea
              aria-label="任务指令"
              value={input}
              rows={2}
              maxLength={900}
              placeholder="例如：改成 300 人，预算 3 万，第一家场地不能用了。"
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault()
                  void parse()
                }
              }}
            />
            <button className="primary" disabled={busy || !input.trim()} onClick={parse}>
              {busy ? <LoaderCircle className="spin" size={17} /> : <ArrowUp size={17} />}{' '}
              {busy ? '解析中' : run ? '预览变更' : '解析任务'}
            </button>
          </section>
        )}
      </main>
      {brief && (
        <div className="mask">
          <form
            className="modal"
            onSubmit={(e) => {
              e.preventDefault()
              void submit('revise', brief)
            }}
          >
            <button
              type="button"
              aria-label="关闭"
              className="dismiss"
              onClick={() => setBrief(undefined)}
            >
              <X size={20} />
            </button>
            <span className="eyebrow">
              {manual ? '手动调整' : fallback ? '规则提取 · 模型未完成解析' : '总指挥 · 已解析'}
            </span>
            <h2>{run ? '确认新版本' : '确认任务简报'}</h2>
            <div className="fields">
              {(
                [
                  ['subject', '活动主题'],
                  ['city', '城市'],
                  ['date', '日期或待定'],
                  ['guests', '参与人数'],
                  ['budget', '预算上限（元）'],
                  ['hours', '进撤场时段'],
                  ['preference', '偏好'],
                ] as const
              ).map(([k, label]) => (
                <label key={k}>
                  {label}
                  <input
                    required={k !== 'preference'}
                    type={typeof brief[k] === 'number' ? 'number' : 'text'}
                    min={1}
                    max={k === 'guests' ? 100000 : 100000000}
                    value={brief[k] || ''}
                    onChange={(e) =>
                      setBrief({
                        ...brief,
                        [k]: typeof brief[k] === 'number' ? +e.target.value : e.target.value,
                      })
                    }
                  />
                </label>
              ))}
              <label>
                排除场地（逗号分隔）
                <input
                  defaultValue={brief.excluded.join('，')}
                  onChange={(e) =>
                    setBrief({
                      ...brief,
                      excluded: e.target.value
                        .split(/[,，]/)
                        .map((x) => x.trim())
                        .filter(Boolean),
                    })
                  }
                />
              </label>
            </div>
            {run ? (
              <div className="diff">
                {diffs.map((x) => (
                  <p key={x}>{x}</p>
                ))}
                {!diffs.length && <p>请至少修改一项条件。若需重新访问网页，可使用「重新调研」。</p>}
              </div>
            ) : (
              <p>日期待定时只做初选。将读取公开网页，不会向供应商发送信息或下单。</p>
            )}
            <div className="modalActions">
              <button type="button" onClick={() => setBrief(undefined)}>
                返回
              </button>
              <button type="submit" className="primary" disabled={busy || (!!run && !diffs.length)}>
                {run ? '确认并重新规划' : '启动协作'} <ArrowRight size={16} />
              </button>
            </div>
          </form>
        </div>
      )}
      {error && (
        <button className="toast" onClick={() => setError('')}>
          {error}　<X size={16} />
        </button>
      )}
    </>
  )
}
createRoot(document.getElementById('root')!).render(<App />)

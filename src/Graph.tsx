import {
  AudioLines,
  ScanSearch,
  ClipboardList,
  Orbit,
  Landmark,
  PackageSearch,
  ShieldCheck,
  Check,
  LoaderCircle,
  ChevronRight,
  Activity,
} from 'lucide-react'
import { type Role, type Version, progress } from './model'

export const roles = {
  lead: { name: '总指挥', tool: '需求拆解 · 任务分派', icon: Orbit, x: 50, y: 47 },
  venue: { name: '场地调研', tool: '浏览器 · 容量核验', icon: ScanSearch, x: 18, y: 24 },
  supply: { name: '采购专员', tool: '公开报价 · 计价单位', icon: PackageSearch, x: 18, y: 70 },
  plan: { name: '活动策划', tool: '时间线 · 现场流程', icon: ClipboardList, x: 50, y: 83 },
  finance: { name: '财务分析', tool: '费用计算 · 预算约束', icon: Landmark, x: 82, y: 24 },
  audit: { name: '审核专员', tool: '事实核对 · 风险检查', icon: ShieldCheck, x: 82, y: 70 },
}
const wires = [
  ['venue', 'M500 470 H430 Q400 470 400 440 V270 Q400 240 370 240 H180'],
  ['supply', 'M500 470 H430 Q400 470 400 500 V670 Q400 700 370 700 H180'],
  ['plan', 'M500 470 V830'],
  ['finance', 'M500 470 H570 Q600 470 600 440 V270 Q600 240 630 240 H820'],
  ['audit', 'M500 470 H570 Q600 470 600 500 V670 Q600 700 630 700 H820'],
] as const
export function Graph({ v, chosen, select }: { v?: Version; chosen?: Role; select: (r: Role) => void }) {
  return (
    <section className="graph panel">
      <div className="graphTitle">
        <strong>
          <Activity size={16} /> 协作拓扑
        </strong>
        <span className="mono">
          {v ? progress(v) : 0} / 06 <b>AGENTS</b>
        </span>
      </div>
      <div className="network">
        <svg className="wires" preserveAspectRatio="none" viewBox="0 0 1000 1000">
          <path
            d="M180 240 V130 Q180 90 208 90 H792 Q820 90 820 130 V240 M180 700 V800 Q180 830 220 830 H780 Q820 830 820 800 V700 M820 240 V700"
            fill="none"
            stroke="#314557"
            strokeDasharray="5 8"
            strokeWidth="1.4"
          />
          {wires.map(([key, path]) => (
            <g key={key} className={v?.tasks[key] || 'waiting'}>
              <path d={path} fill="none" strokeWidth="1.6" vectorEffect="non-scaling-stroke" />
              <path
                className="flow"
                d={path}
                fill="none"
                strokeWidth="2"
                vectorEffect="non-scaling-stroke"
              />
            </g>
          ))}
        </svg>
        {Object.entries(roles).map(([k, r]) => {
          const key = k as Role,
            state = v?.tasks[key] || 'waiting',
            Icon = r.icon
          return (
            <button
              key={key}
              className={'agent ' + key + ' ' + state + (chosen === key ? ' chosen' : '')}
              style={{ left: r.x + '%', top: r.y + '%' }}
              onClick={() => select(key)}
            >
              {key === 'lead' ? (
                <div className="orbit">
                  <div>
                    <AudioLines size={36} />
                  </div>
                </div>
              ) : (
                <span className="agenticon">
                  <Icon size={21} />
                </span>
              )}
              <span className="agentname">
                <b>{r.name}</b>
                <small>
                  {state === 'running' ? (v?.status === 'paused' ? '已暂停' : '执行中…') : r.tool}
                </small>
              </span>
              {state === 'running' ? (
                <LoaderCircle size={15} className="spin" />
              ) : state === 'done' ? (
                <Check size={16} />
              ) : (
                <ChevronRight size={14} />
              )}
            </button>
          )
        })}
      </div>
      <div className="legend">
        <span>
          <i />
          待命
        </span>
        <span>
          <i />
          执行中
        </span>
        <span>
          <i />
          已完成
        </span>
      </div>
    </section>
  )
}

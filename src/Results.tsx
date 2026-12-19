import { useState } from 'react'
import {
  ExternalLink,
  ArrowUpRight,
  FileText,
  Receipt,
  FileCheck2,
  Radio,
  Globe2,
  ChevronRight,
  CircleAlert,
  ScanLine,
  X,
} from 'lucide-react'
import { type Version, type Source, type Run, money, status } from './model'

export function SourceViewer({
  v,
  chosen,
  onChoose,
}: {
  v: Version
  chosen: string
  onChoose: (id: string) => void
}) {
  const [zoom, setZoom] = useState(false)
  const source: Source | undefined = v.sources.find((x) => x.id === chosen) || v.sources.at(-1)
  if (!source)
    return (
      <div className="empty panel">
        <Globe2 size={40} />
        <h2>等待公开网页证据</h2>
        <p>核验成功后，原文、采集时间和页面快照会显示在这里。</p>
      </div>
    )
  const venue = v.venues.find((x) => x.source === source.id)
  const url = '/api/evidence/' + source.shot
  return (
    <div className="sources">
      <section className="panel sourceList">
        <h3>
          <Radio size={17} /> 来源索引 <span>{v.sources.length}</span>
        </h3>
        {v.sources.map((s, i) => (
          <button key={s.id} className={s === source ? 'picked' : ''} onClick={() => onChoose(s.id)}>
            <span className="mono">S{String(i + 1).padStart(2, '0')}</span>
            <div>
              <b>{s.title.split('|').at(-1)}</b>
              <small>{new URL(s.url).hostname}</small>
            </div>
            <ChevronRight size={16} />
          </button>
        ))}
      </section>
      <section className="panel paper">
        <div className="sourceHeading">
          <span className="eyebrow">网页证据 · {source.id}</span>
          <a href={source.url} target="_blank" rel="noreferrer">
            查看原网页 <ExternalLink size={14} />
          </a>
        </div>
        <h2>{source.title}</h2>
        <p>
          采集于 {source.time.replace('T', ' ')} ·{' '}
          {source.shot ? '隔离浏览器排版快照' : '已取到网页文本，未取得快照'}
        </p>
        {venue && (
          <blockquote>
            {venue.quote}　·　{venue.status}
          </blockquote>
        )}
        {source.offers.map((o, i) => (
          <blockquote key={i}>{o.quote}</blockquote>
        ))}
        {source.shot && (
          <button className="shot" onClick={() => setZoom(true)}>
            <img src={url} alt="浏览器采集的页面原文" />
            <span>
              <ScanLine size={16} /> 放大快照
            </span>
          </button>
        )}
        {source.rooms.length > 1 && (
          <details>
            <summary>查阅全部 {source.rooms.length} 条厅室记录</summary>
            {source.rooms.map((r, i) => (
              <div key={i} className="detailRow">
                {r.quote}
              </div>
            ))}
          </details>
        )}
        <p>只读采集 · 停用网页脚本与外部资源。公开资料不能保证实际档期或成交价。</p>
      </section>
      {zoom && (
        <div className="mask" onClick={() => setZoom(false)}>
          <button className="close" aria-label="关闭">
            <X />
          </button>
          <img className="zoom" src={url} alt="网页大图" />
        </div>
      )}
    </div>
  )
}

export function Results({ v, run, jump }: { v: Version; run: Run; jump: (s: string) => void }) {
  const previous = run.versions[v.revision - 2]
  const balance = v.balance
  const index = (id: string) =>
    'S' + String(1 + v.sources.findIndex((s) => s.id === id)).padStart(2, '0')
  return (
    <div className="deliver">
      <div>
        <section className="panel reportBlock">
          <span className="eyebrow">
            版本 V{v.revision} · {status[v.status]}
          </span>
          <h2>初选建议</h2>
          <p className="recommend">{v.summary || '调研进行中，可先查看已采集的候选资料。'}</p>
          {v.issues.map((x) => (
            <div key={x} className="issue">
              <CircleAlert size={14} />
              {x}
            </div>
          ))}
          {v.changes.length > 0 && (
            <div className="diff">
              <b>对比 V{v.revision - 1}</b>
              {v.changes.map((x) => (
                <p key={x}>{x}</p>
              ))}
              {previous?.balance && balance && (
                <p>
                  参考成本　{money(previous.balance.known)} → {money(balance.known)}
                </p>
              )}
            </div>
          )}
        </section>
        <section className="panel reportBlock">
          <h3>
            候选场地 <span>{v.venues.length} 家</span>
          </h3>
          {!v.venues.length && <p>暂无已核实的场地</p>}
          {v.venues.map((x) => (
            <button
              className={'venueRow ' + (x.status === '已排除' ? 'off' : '')}
              key={x.source}
              onClick={() => jump(x.source)}
            >
              <div>
                <b>{x.hotel}</b>
                <small>
                  {x.room}
                  {x.capacity ? ' · 剧院 ' + x.capacity + ' 人' : ''}
                </small>
              </div>
              <span className={x.status === '容量已核' ? 'good' : 'warn'}>{x.status}</span>
              <span className="ref">
                {index(x.source)} <ArrowUpRight size={13} />
              </span>
            </button>
          ))}
        </section>
        <section className="panel reportBlock">
          <h3>现场流程</h3>
          {v.schedule.map(([t, task, owner], i) => (
            <div className="eventRow" key={i}>
              <strong>{t}</strong>
              <span>{task}</span>
              <small>{owner}</small>
            </div>
          ))}
        </section>
      </div>
      <div>
        <section className="panel reportBlock">
          <h3>
            预算核算 <span>人民币 · 元</span>
          </h3>
          <div className="bigNumber">
            {balance ? money(balance.known) : '—'}
            <small> / {money(v.brief.budget * 100)}</small>
          </div>
          <div className="meter">
            <i
              className={balance?.excess ? 'over' : ''}
              style={{ width: Math.min(100, (balance?.known || 0) / v.brief.budget) + '%' }}
            />
          </div>
          <p className={balance?.excess ? 'warn' : ''}>
            {balance?.state || '等待报价'}
            {balance?.excess ? ' ' + money(balance.excess) : ''}
          </p>
          {v.lines.map((x) => (
            <button
              key={x.kind}
              className="venueRow"
              onClick={() => jump(x.source)}
              disabled={!x.source}
            >
              <div>
                <b>{x.kind}</b>
                {x.source && (
                  <small>
                    {x.qty} {x.unit} × {money(x.price)} · {index(x.source)}
                  </small>
                )}
              </div>
              <strong>
                {x.subtotal === null ? '待询' : money(x.subtotal) + (x.lower ? ' 起' : '')}
              </strong>
              {x.source && <ArrowUpRight size={16} />}
            </button>
          ))}
          <p>金额仅包含能定位到原文的已知费用，未知费用不计为零。点击费用查看报价条件。</p>
        </section>
        <section className="panel reportBlock">
          <h3>
            下载交付物 <span>V{v.revision}</span>
          </h3>
          {(
            [
              ['plan', '发布会策划', 'DOCX', FileText],
              ['budget', '预算明细与证据', 'XLSX', Receipt],
              ['checklist', '执行清单', 'XLSX', FileCheck2],
            ] as const
          ).map(([kind, label, fmt, Icon]) => (
            <a
              key={kind}
              className="download"
              href={'/api/runs/' + run.id + '/versions/' + v.revision + '/exports/' + kind}
              download
            >
              <Icon size={19} />
              {label}
              <small>{fmt} ↓</small>
            </a>
          ))}
        </section>
      </div>
    </div>
  )
}

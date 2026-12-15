import { useState } from "react";
import { CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiUrl, useApi } from "../api";
import { Block, Figure, Notice, PageHead, Skeleton } from "../components/ui";
import { day, percent } from "../format";

type Rates = { ivv: number; ief: number };
type Event = { date: string; change_bps: number };
type Point = Rates & { session: number; date: string };

interface ShockData {
  event: Event & { url: string };
  events: Event[];
  assets: Record<keyof Rates, string>;
  window: number;
  max_window: number;
  points: Point[];
  comparison: { label: string; count: number; announcement: Rates; through_window: Rates }[];
  data: { kind: string; label: string; synthetic: boolean; notice: string; retrieved: string; file: string };
  scope: string;
  method: string;
  sources: { label: string; url: string }[];
}

const assetKeys = ["ivv", "ief"] as const;

function eventLabel(event: Event) {
  return `${day(event.date)} · ${Math.abs(event.change_bps)} bp ${event.change_bps > 0 ? "hike" : "cut"}`;
}

function ShockResults({ data }: { data: ShockData }) {
  const dayZero = data.points[data.window];
  const after = data.points[data.points.length - 1];

  return (
    <div className="stack">
      <div className="grid cols-2">
        {assetKeys.map(asset => (
          <Figure key={asset} label={data.assets[asset]} value={percent(after[asset], 2, true)}
            note={`Through day +${data.window} · Announcement day ${percent(dayZero[asset], 2, true)}`}
            tone={after[asset] > 0 ? "pos" : after[asset] < 0 ? "neg" : undefined} />
        ))}
      </div>
      <Block title="Returns around the announcement" sub="Trading sessions before and after day 0">
        <div style={{ height: 285 }}>
          <ResponsiveContainer>
            <LineChart data={data.points} aria-label="Stock and Treasury bond returns around the selected Fed announcement"
              margin={{ top: 8, right: 10, bottom: 0, left: 0 }}>
              <CartesianGrid vertical={false} />
              <XAxis dataKey="session" type="number" domain={[-data.window, data.window]}
                ticks={data.points.map(point => point.session)} tickLine={false} axisLine={false} />
              <YAxis width={54} tickFormatter={(value) => percent(value, 1)} tickLine={false} axisLine={false} />
              <ReferenceLine y={0} stroke="var(--rule-strong)" />
              <ReferenceLine x={0} stroke="var(--faint)" strokeDasharray="4 4" />
              <Tooltip labelFormatter={(session, items) => `Day ${session} · ${day(items[0]?.payload?.date)}`}
                formatter={(value) => percent(Number(value), 2, true)} />
              <Legend iconType="plainline" />
              <Line dataKey="ivv" name={data.assets.ivv} stroke="var(--accent)" strokeWidth={2.5} dot={{ r: 3 }} />
              <Line dataKey="ief" name={data.assets.ief} stroke="#2563eb" strokeWidth={2.5} dot={{ r: 3 }} strokeDasharray="5 3" />
            </LineChart>
          </ResponsiveContainer>
        </div>
        <p className="small muted">{data.method}</p>
      </Block>

      <Block title="Rate hikes vs. rate cuts"
        sub={`Median returns on announcement day and through day +${data.window}, measured from the prior close`}>
        <div className="scroll-x">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">Fed decision</th><th scope="col" className="right">Events</th>
                <th scope="col" className="right">Stocks · day 0</th><th scope="col" className="right">Bonds · day 0</th>
                <th scope="col" className="right">Stocks · day +{data.window}</th>
                <th scope="col" className="right">Bonds · day +{data.window}</th>
              </tr>
            </thead>
            <tbody>
              {data.comparison.map(group => (
                <tr key={group.label}>
                  <th scope="row">{group.label}</th><td className="right">{group.count}</td>
                  {assetKeys.map(asset => <td key={`day-zero-${asset}`} className="right">{percent(group.announcement[asset], 2, true)}</td>)}
                  {assetKeys.map(asset => <td key={`window-${asset}`} className="right">{percent(group.through_window[asset], 2, true)}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Block>
      <div className="row small">
        {data.sources.map(source => <a key={source.url} href={source.url} target="_blank" rel="noreferrer">{source.label}</a>)}
      </div>
    </div>
  );
}

export default function MarketShock() {
  const [announcement, setAnnouncement] = useState<string>();
  const [window, setWindow] = useState<number>();
  const { data, error, loading } = useApi<ShockData>(apiUrl("markets/shock", { announcement, window }));

  return (
    <>
      <PageHead kicker="Markets & macro" title="Market Shock Lab">
        Compare how stocks and Treasury bonds moved around Fed rate hikes and cuts.
      </PageHead>
      {data && (
        <>
          <Notice tone={data.data.synthetic ? "warn" : "info"}>
            <strong>{data.data.label}</strong>
            {!data.data.synthetic && <> · retrieved {data.data.retrieved}</>}. {data.data.notice}
          </Notice>
          <p className="small muted">{data.scope}</p>
          <div className="toolbar">
            <label className="field">
              <span>Fed announcement</span>
              <select className="input" value={announcement ?? data.event.date} onChange={event => setAnnouncement(event.target.value)}>
                {data.events.map(event => <option key={event.date} value={event.date}>{eventLabel(event)}</option>)}
              </select>
            </label>
            <label className="field">
              <span>Trading sessions before and after</span>
              <select className="input" value={window ?? data.window} onChange={event => setWindow(Number(event.target.value))}>
                {Array.from({ length: data.max_window }, (_, index) => index + 1).map(sessions => (
                  <option key={sessions} value={sessions}>{sessions}</option>
                ))}
              </select>
            </label>
            <a className="small" href={data.event.url} target="_blank" rel="noreferrer">Read the selected Fed statement</a>
          </div>
        </>
      )}
      {error ? <Notice tone="warn">{error}</Notice> : loading || !data ? <Skeleton height={400} /> : <ShockResults data={data} />}
    </>
  );
}

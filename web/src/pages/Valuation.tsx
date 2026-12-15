import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from "recharts";
import { apiUrl, useApi } from "../api";
import { Block, Figure, Notice, PageHead, Skeleton } from "../components/ui";
import { number, percent } from "../format";

interface ValuationData {
  data: { kind: string; label: string; synthetic: boolean; notice: string; retrieved: string; first_month: string; last_month: string; cpi_base: string };
  sources: { label: string; url: string }[];
  present_value: {
    discount_rate: number; years: number; first_year: number; last_year: number;
    volatility: { price: number; present_value: number };
    series: { year: number; price: number; present_value: number }[];
    assumptions: string;
  };
  cape: {
    horizon_years: number; observations: number; independent_windows: number; first_start: string; last_start: string;
    fit: { slope: number; slope_se: number; slope_low: number; slope_high: number; r_squared: number };
    non_overlapping: { slope: number; windows: number };
    buckets: { bucket: string; cape_low: number; cape_high: number; months: number; median_return: number }[];
    latest: { month: string; cape: number };
    points: { month: string; cape: number; future_return: number; decade_start: boolean }[];
    method: string;
    conclusion: string;
  };
}

function PresentValue({ pv, base }: { pv: ValuationData["present_value"]; base: string }) {
  return (
    <Block title="1 · Dividend present value (illustration)"
      sub={`Real January price vs. the present value of the dividends actually paid afterwards, ${pv.first_year}–${pv.last_year}`}>
      <div className="stack">
        <div className="grid cols-3">
          <Figure label="Constant real discount rate" value={percent(pv.discount_rate, 2)} note="Sample average real total return" />
          <Figure label="Volatility of the price" value={percent(pv.volatility.price)} note="Std. dev. of annual log changes" />
          <Figure label="Volatility of the present value" value={percent(pv.volatility.present_value)} note="Same measure, dividend-based value" />
        </div>
        <div style={{ height: 300 }}>
          <ResponsiveContainer>
            <LineChart data={pv.series} aria-label="Real stock price and dividend present value by year" margin={{ top: 8, right: 10, bottom: 0, left: 0 }}>
              <CartesianGrid vertical={false} />
              <XAxis dataKey="year" tickLine={false} axisLine={false} minTickGap={24} />
              <YAxis scale="log" domain={["auto", "auto"]} width={60} tickFormatter={value => number(value)} tickLine={false} axisLine={false} />
              <Tooltip formatter={(value, name) => [number(Number(value), 1), name]} />
              <Legend iconType="plainline" />
              <Line dataKey="price" name="Real price (January)" stroke="var(--accent)" strokeWidth={2} dot={false} />
              <Line dataKey="present_value" name="Present value of later dividends" stroke="#2563eb" strokeWidth={2} dot={false} strokeDasharray="5 3" />
            </LineChart>
          </ResponsiveContainer>
        </div>
        <p className="small muted">Log scale, in {base} dollars (CPI base month {base}). {pv.assumptions}</p>
      </div>
    </Block>
  );
}

function CapeStudy({ cape }: { cape: ValuationData["cape"] }) {
  const overlapping = cape.points.filter(point => !point.decade_start);
  const decades = cape.points.filter(point => point.decade_start);
  return (
    <Block title={`2 · CAPE and the next ${cape.horizon_years} years`}
      sub={`Each month's CAPE against the annualised real total return over the following ${cape.horizon_years} years`}>
      <div className="stack">
        <div className="grid cols-3">
          <Figure label="Monthly observations" value={number(cape.observations)}
            note={`Windows start ${cape.first_start} to ${cape.last_start}; they overlap`} />
          <Figure label="Non-overlapping decades" value={number(cape.independent_windows)} note="The effective amount of evidence" />
          <Figure label="Slope per unit of log CAPE" value={cape.fit.slope.toFixed(3)}
            note={`95% Newey–West interval ${cape.fit.slope_low.toFixed(3)} to ${cape.fit.slope_high.toFixed(3)}`}
            tone={cape.fit.slope_high < 0 ? "neg" : cape.fit.slope_low > 0 ? "pos" : undefined} />
        </div>
        <div style={{ height: 320 }}>
          <ResponsiveContainer>
            <ScatterChart aria-label="CAPE against the subsequent 10-year annualised real return" margin={{ top: 8, right: 10, bottom: 8, left: 0 }}>
              <CartesianGrid />
              <XAxis dataKey="cape" type="number" scale="log" domain={["auto", "auto"]} name="CAPE" tickFormatter={value => number(value)}
                label={{ value: "CAPE (log scale)", position: "insideBottom", offset: -4, fontSize: 12 }} />
              <YAxis dataKey="future_return" type="number" name="Next 10-year real return" width={56}
                tickFormatter={value => percent(value, 0)} />
              <ZAxis range={[14, 14]} />
              <Tooltip formatter={(value, name) => [name === "CAPE" ? number(Number(value), 1) : percent(Number(value), 1), name]}
                labelFormatter={() => ""} />
              <Legend />
              <Scatter name="Overlapping monthly windows" data={overlapping} fill="var(--faint)" fillOpacity={0.45} />
              <Scatter name="One window per decade" data={decades} fill="var(--accent)" />
            </ScatterChart>
          </ResponsiveContainer>
        </div>
        <div className="scroll-x">
          <table className="table">
            <thead>
              <tr><th scope="col">CAPE quintile</th><th scope="col" className="right">CAPE range</th>
                <th scope="col" className="right">Months</th><th scope="col" className="right">Median next 10-year real return</th></tr>
            </thead>
            <tbody>
              {cape.buckets.map(bucket => (
                <tr key={bucket.bucket}>
                  <th scope="row">{bucket.bucket}</th>
                  <td className="right">{number(bucket.cape_low, 1)}–{number(bucket.cape_high, 1)}</td>
                  <td className="right">{number(bucket.months)}</td>
                  <td className="right">{percent(bucket.median_return, 1, true)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <Notice><strong>What this supports.</strong> {cape.conclusion} Non-overlapping check: slope {cape.non_overlapping.slope.toFixed(3)} from {cape.non_overlapping.windows} decades. Latest CAPE: {number(cape.latest.cape, 1)} ({cape.latest.month}).</Notice>
        <p className="small muted">{cape.method}</p>
      </div>
    </Block>
  );
}

export default function Valuation() {
  const { data, error, loading } = useApi<ValuationData>(apiUrl("valuation", {}));
  return (
    <>
      <PageHead kicker="Markets & macro" title="Valuation study">
        Two Shiller-style questions about U.S. stocks: did prices move more than the dividends behind them, and did high valuations come before lower long-run returns?
      </PageHead>
      {error ? <Notice tone="warn">{error}</Notice> : loading || !data ? <Skeleton height={500} /> : (
        <div className="stack">
          <Notice tone={data.data.synthetic ? "warn" : "info"}>
            <strong>{data.data.label}</strong>
            {!data.data.synthetic && <> · retrieved {data.data.retrieved}</>} · {data.data.first_month} to {data.data.last_month}. {data.data.notice}
          </Notice>
          <PresentValue pv={data.present_value} base={data.data.cpi_base} />
          <CapeStudy cape={data.cape} />
          {data.sources.length > 0 && (
            <div className="row small">
              {data.sources.map(source => <a key={source.url} href={source.url} target="_blank" rel="noreferrer">{source.label}</a>)}
            </div>
          )}
        </div>
      )}
    </>
  );
}

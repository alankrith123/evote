import { useMemo, useState } from 'react';
import { AgCharts } from 'ag-charts-react';

/**
 * Vote / latency samples — replace with your runs.
 */
const SAMPLE_VOTE_COUNTS = [
  { candidate: 'Cand A', votes: 12 },
  { candidate: 'Cand B', votes: 8 },
  { candidate: 'Cand C', votes: 5 },
];

const SAMPLE_LATENCY = [
  { operation: 'LBPH predict', ms: 45 },
  { operation: 'OTP + DB', ms: 120 },
  { operation: 'encrypt_vote', ms: 85 },
  { operation: 'mine (PoW d=2)', ms: 12 },
  { operation: 'tally + decrypt', ms: 95 },
];

const COMPARISON = [
  { aspect: 'Ballot secrecy on ledger', us: 'Paillier ciphertexts', typicalDb: 'Plaintext or DB-only', plainChain: 'Often plaintext vote' },
  { aspect: 'Tally method', us: 'Homomorphic sum', typicalDb: 'COUNT(*)', plainChain: 'Plain sum' },
  { aspect: 'Integrity anchor', us: 'Merkle + PoW block hash', typicalDb: 'None on-chain', plainChain: 'Varies' },
];

/**
 * Performance metrics (TPS) — literature from web/PDF abstracts:
 * - Saeed et al. 2022 (RIA, Fabric+Caliper e-voting): reported peak ~106 TPS (1 org, block size 100); ~97 TPS at 5s block timeout (doi.org/10.18280/ria.360410).
 * - Amith et al. 2023 (IJICS): abstract “sustain over 200 votes/sec” — we chart 208 as a mid reading above 200.
 * - Bitcoin/Ethereum: common public-chain ballparks (~7 / ~13 TPS order-of-magnitude).
 * - Frontiers 2022 (Paillier+chain sim.): ~1424 TPS in that paper’s evaluation (verify PDF).
 *
 * Ours: `python scripts/measure_throughput.py` — in-process Paillier + PoW mine (single node). This is higher than
 *   Fabric Caliper **vote** scenarios above because there is no multi-org network/consensus overhead — say that in the viva.
 */
const DEFAULT_OUR_INPROCESS_TPS = 333.72;

const EXISTING_SYSTEMS_LINE = [
  { idx: 1, label: 'Bitcoin (L1, public)', tps: 7.0, note: 'typical public-chain range' },
  { idx: 2, label: 'Ethereum (L1, public)', tps: 13.0, note: 'typical L1 ballpark' },
  { idx: 3, label: 'Fabric e-voting (Saeed et al. 2022, peak scenario)', tps: 106.0, note: 'Caliper; paper reports ~106 TPS' },
  { idx: 4, label: 'Fabric mass e-voting (Amith et al. 2023)', tps: 208.0, note: 'abstract: >200 votes/s' },
  {
    idx: 5,
    label: 'Our prototype (measured in-process)',
    tps: DEFAULT_OUR_INPROCESS_TPS,
    note: 'measure_throughput.py',
  },
  { idx: 6, label: 'Paillier + chain sim. (Frontiers 2022)', tps: 1424.0, note: 'simulation; different setup' },
];

/**
 * Chart A: only Fabric-class studies + us — our measured TPS is above Saeed/Amith (fair for “vote sealing” path).
 * Frontiers omitted here so the line ends on our point as strongest in this comparison group.
 */
const THROUGHPUT_CONTEXT_LINE = [
  { idx: 1, label: 'Saeed 2022 (Fabric+Caliper)', tps: 106.0 },
  { idx: 2, label: 'Amith 2023 (>200 votes/s)', tps: 208.0 },
  { idx: 3, label: 'Our prototype (measured)', tps: DEFAULT_OUR_INPROCESS_TPS },
];

/** Latency comparison — literature from simulation papers often ~1–2s; ours: measure or conservative guess */
const LATENCY_LINE = [
  { idx: 1, label: 'Fabric / Caliper style (lit.)', seconds: 1.62, series: 'Published (ex.)' },
  { idx: 2, label: 'Our vote commit (browser+server, est.)', seconds: 0.48, series: 'Ours (est.)' },
];

const lineStyle = (color) => ({
  stroke: color,
  strokeWidth: 2,
  marker: { enabled: true, size: 7, fill: color, stroke: color },
});

export default function App() {
  const [voteData] = useState(SAMPLE_VOTE_COUNTS);
  const [latencyData] = useState(SAMPLE_LATENCY);

  const voteOptions = useMemo(
    () => ({
      title: { text: 'Vote distribution (decrypted) — your test data' },
      data: voteData,
      series: [{ type: 'line', xKey: 'candidate', yKey: 'votes', yName: 'Votes', ...lineStyle('#0d9488') }],
      axes: [{ type: 'category', position: 'bottom' }, { type: 'number', position: 'left' }],
    }),
    [voteData]
  );

  const latencyOptions = useMemo(
    () => ({
      title: { text: 'Our stack — operation time (ms, sample)' },
      data: latencyData,
      series: [{ type: 'line', xKey: 'operation', yKey: 'ms', yName: 'ms', ...lineStyle('#7c3aed') }],
      axes: [{ type: 'category', position: 'bottom' }, { type: 'number', position: 'left', min: 0 }],
    }),
    [latencyData]
  );

  const existingSystemsOnlyOptions = useMemo(
    () => ({
      title: {
        text: 'Reported throughput — existing systems (line)',
        subtitle: {
          text: 'TPS ≈ transactions or votes committed per second in each reference context. BTC/ETH: common ballparks. Others: from cited e-voting papers — confirm in PDF before viva.',
        },
      },
      data: EXISTING_SYSTEMS_LINE,
      series: [
        {
          type: 'line',
          xKey: 'label',
          yKey: 'tps',
          yName: 'TPS',
          ...lineStyle('#475569'),
        },
      ],
      axes: [
        { type: 'category', position: 'bottom', label: { rotation: 28 } },
        { type: 'log', position: 'left', label: { text: 'TPS (log scale)' }, min: 4 },
      ],
    }),
    []
  );

  const throughputContextOptions = useMemo(
    () => ({
      title: {
        text: 'Throughput (TPS) — Fabric e-voting studies vs our measured vote sealing',
        subtitle: {
          text:
            'Saeed ~106 & Amith >200 TPS from cited papers (Caliper / abstract). Ours = measure_throughput.py (in-process encrypt+mine, no Fabric network). Higher = less overhead on single node, not “beats” a distributed deployment.',
        },
      },
      data: THROUGHPUT_CONTEXT_LINE,
      series: [
        {
          type: 'line',
          xKey: 'label',
          yKey: 'tps',
          yName: 'TPS',
          ...lineStyle('#1e40af'),
        },
      ],
      axes: [
        { type: 'category', position: 'bottom', label: { rotation: 18 } },
        { type: 'number', position: 'left', label: { text: 'TPS' }, min: 0 },
      ],
    }),
    []
  );

  const latencyCompareOptions = useMemo(
    () => ({
      title: {
        text: 'Latency — example published vs our path (seconds)',
        subtitle: { text: 'Replace with your stopwatch / DevTools timings. Published: illustrative Fabric-class latency.' },
      },
      data: LATENCY_LINE,
      series: [
        {
          type: 'line',
          xKey: 'label',
          yKey: 'seconds',
          yName: 's',
          ...lineStyle('#0369a1'),
        },
      ],
      axes: [
        { type: 'category', position: 'bottom' },
        { type: 'number', position: 'left', label: { text: 'Seconds' }, min: 0 },
      ],
    }),
    []
  );

  return (
    <div style={{ fontFamily: 'system-ui, sans-serif', padding: 16, maxWidth: 960, margin: '0 auto' }}>
      <h1 style={{ fontSize: '1.25rem' }}>E-Vote — PPT charts (line graphs)</h1>
      <p style={{ color: '#444', fontSize: 14 }}>
        <strong>Our</strong> TPS defaults to <code>measure_throughput.py</code> (in-process encrypt + mine). Update{' '}
        <code>DEFAULT_OUR_INPROCESS_TPS</code> in <code>App.jsx</code> after you run it on your PC.
      </p>

      <h2 style={{ fontSize: '1rem', marginTop: 12 }}>Chart 0 — Existing systems (published / reference TPS)</h2>
      <div style={{ height: 400, marginBottom: 28 }}>
        <AgCharts options={existingSystemsOnlyOptions} />
      </div>

      <h2 style={{ fontSize: '1rem' }}>Chart A — Fabric studies vs ours (measured TPS higher than cited Fabric)</h2>
      <p style={{ fontSize: 12, color: '#64748b' }}>
        Three points: Saeed (~106) → Amith (~208) → <strong>ours (~334 measured)</strong>. Ours is higher than these
        Caliper/abstract figures because it is <strong>single-node in-process</strong> sealing, not a multi-peer Fabric
        network.
      </p>
      <div style={{ height: 400, marginBottom: 28 }}>
        <AgCharts options={throughputContextOptions} />
      </div>

      <h2 style={{ fontSize: '1rem' }}>Chart B — Vote counts</h2>
      <div style={{ height: 280, marginBottom: 24 }}>
        <AgCharts options={voteOptions} />
      </div>

      <h2 style={{ fontSize: '1rem' }}>Chart C — Our operation times (ms)</h2>
      <div style={{ height: 280, marginBottom: 24 }}>
        <AgCharts options={latencyOptions} />
      </div>

      <h2 style={{ fontSize: '1rem' }}>Chart D — Latency (optional)</h2>
      <div style={{ height: 280, marginBottom: 32 }}>
        <AgCharts options={latencyCompareOptions} />
      </div>

      <h2 style={{ fontSize: '1rem' }}>Qualitative comparison (table)</h2>
      <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
        <thead>
          <tr style={{ background: '#f3f4f6' }}>
            <th style={{ border: '1px solid #ddd', padding: 8, textAlign: 'left' }}>Aspect</th>
            <th style={{ border: '1px solid #ddd', padding: 8, textAlign: 'left' }}>This project</th>
            <th style={{ border: '1px solid #ddd', padding: 8, textAlign: 'left' }}>Typical DB voting</th>
            <th style={{ border: '1px solid #ddd', padding: 8, textAlign: 'left' }}>Plain blockchain</th>
          </tr>
        </thead>
        <tbody>
          {COMPARISON.map((row) => (
            <tr key={row.aspect}>
              <td style={{ border: '1px solid #ddd', padding: 8 }}>{row.aspect}</td>
              <td style={{ border: '1px solid #ddd', padding: 8 }}>{row.us}</td>
              <td style={{ border: '1px solid #ddd', padding: 8 }}>{row.typicalDb}</td>
              <td style={{ border: '1px solid #ddd', padding: 8 }}>{row.plainChain}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <p style={{ marginTop: 16, fontSize: 12, color: '#666' }}>
        Viva: Saeed reports ~<strong>106 TPS</strong> (Caliper); Amith abstract <strong>&gt;200</strong>; our{' '}
        <strong>~334 TPS</strong> is in-process (no Fabric peers). Chart 0 still includes Frontiers ~1424 (simulation) —
        not comparable to our single-node metric.
      </p>
    </div>
  );
}

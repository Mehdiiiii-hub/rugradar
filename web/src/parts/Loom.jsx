import gsap from 'gsap';
import { useEffect, useMemo, useRef, useState } from 'react';

import CountUp from '../bits/CountUp.jsx';
import { dollars, percent, reducedMotion, short } from '../format.js';
import { DYES, Rug, threadsOf } from '../rug.js';

const ROLES = {
  creator: 'Creator',
  launch: 'Bought at launch',
  wallet: 'Large wallets',
  program: 'Unknown program',
  exchange: 'Exchange',
  locked: 'Locked',
  burned: 'Burned',
  pool: 'In the pool',
  crowd: 'Everyone else'
};

/** The rug beside the analysis: it weaves during a scan, answers the pointer and can be pulled. */
export default function Loom({ analysis, isExample, progress, checks, focused }) {
  const canvas = useRef(null);
  const rug = useRef(null);
  const [tip, setTip] = useState(null);
  const threads = useMemo(() => (analysis ? threadsOf(analysis) : []), [analysis]);
  const busy = progress !== null;

  useEffect(() => {
    rug.current = new Rug(canvas.current);
    return () => rug.current.destroy();
  }, []);

  // During a scan, each answered check weaves one more band of undyed wool.
  const answered = Object.values(progress ?? {}).filter(state => state !== 'running').length;
  useEffect(() => {
    if (!busy) return;
    if (answered === 0) rug.current.set({ woven: 0, dyed: 0, pulled: 0, focus: 0 });
    rug.current.weave((answered + 0.6) / (checks.length + 0.6), 1.2);
  }, [busy, answered, checks.length]);

  // Then the dye spreads from the centre.
  useEffect(() => {
    if (!threads.length) return undefined;
    const r = rug.current;
    const started = r.state.woven > 0 && r.state.dyed === 0;
    r.setThreads(threads);
    if (reducedMotion()) {
      r.set({ woven: 1, dyed: 1, pulled: 0, focus: 0 });
      return undefined;
    }
    r.set({ woven: started ? r.state.woven : 0, dyed: 0, pulled: 0, focus: 0 });
    const timeline = gsap.timeline().add(r.weave(1, started ? 0.4 : 1.4)).add(r.dye(1.5), '-=0.3');
    return () => timeline.kill();
  }, [threads]);

  useEffect(() => rug.current.focus(focused), [focused]);

  const move = event => {
    const thread = rug.current.state.dyed === 1 && rug.current.threadAt(event.clientX, event.clientY);
    if (!thread) return setTip(null);
    const box = canvas.current.getBoundingClientRect();
    return setTip({ thread, x: event.clientX - box.left, y: event.clientY - box.top });
  };

  return (
    <aside className="loom" aria-label="Supply of the token, as a rug">
      <div className="frame">
        <canvas
          ref={canvas}
          onPointerMove={move}
          onPointerLeave={() => setTip(null)}
          role="img"
          aria-label={threads.length ? `Rug of ${analysis.symbol}: ${describe(threads)}` : 'Empty loom'}
        />
        {tip && (
          <div className="tip" style={{ left: tip.x, top: tip.y }}>
            <strong>{percent(tip.thread.share, 1)}</strong> {ROLES[tip.thread.role]}
            {tip.thread.owner && <code>{tip.thread.label || short(tip.thread.owner)}</code>}
          </div>
        )}
      </div>
      {busy ? (
        <ol className="checks" aria-live="polite">
          {checks.map(({ key, label }) => <Check key={key} label={label} state={progress[key]} />)}
        </ol>
      ) : (
        <>
          <Legend threads={threads} onFocus={owners => rug.current.focus(owners)} />
          {isExample && threads.length > 0 && (
            <p className="hint">
              Each knot is the same small slice of a token&rsquo;s supply, dyed by who holds it. This one is an
              invented token whose launch was rigged.
            </p>
          )}
          {!isExample && <Exits analysis={analysis} threads={threads} rug={rug} />}
        </>
      )}
    </aside>
  );
}

const describe = threads =>
  sums(threads).map(({ role, share }) => `${ROLES[role]} ${percent(share)}`).join(', ');

function sums(threads) {
  const totals = {};
  for (const { role, share } of threads) totals[role] = (totals[role] ?? 0) + share;
  return Object.keys(DYES).filter(role => totals[role]).map(role => ({ role, share: totals[role] }));
}

function Legend({ threads, onFocus }) {
  return (
    <ul className="legend">
      {sums(threads).map(({ role, share }) => {
        const owners = threads.filter(t => t.role === role && t.owner).map(t => t.owner);
        return (
          <li key={role} onPointerEnter={() => onFocus(owners)} onPointerLeave={() => onFocus(null)}>
            <i style={{ background: DYES[role][0] }} />
            {ROLES[role]} <b>{percent(share)}</b>
          </li>
        );
      })}
    </ul>
  );
}

function Check({ label, state }) {
  const kind = !state ? 'waiting' : state === 'running' ? 'reading' : state.split(': ')[0];
  return <li data-state={kind}>{label} <span>{kind === 'ok' ? 'read' : kind}</span></li>;
}

/** Pull a group out of the rug and read what it does to the pool. */
function Exits({ analysis, threads, rug }) {
  const [chosen, setChosen] = useState(0);
  const [pulled, setPulled] = useState(false);
  const exit = analysis.exits[chosen];
  if (!exit) {
    return (
      <p className="hint">
        The effect of a sale cannot be computed for this kind of pool: RugRadar only knows the arithmetic of
        constant-product pools.
      </p>
    );
  }

  const choose = index => {
    setChosen(index);
    if (pulled) rug.current.mend(0.4);
    setPulled(false);
  };
  const toggle = () => {
    const owners =
      exit.key === 'liquidity' ? threads.filter(t => t.role === 'pool').map(t => t.owner) : exit.who;
    if (pulled) rug.current.mend();
    else rug.current.pull(owners, reducedMotion() ? 0 : 2.2);
    setPulled(!pulled);
  };

  return (
    <div className="exits">
      <fieldset>
        <legend>What if</legend>
        {analysis.exits.map((option, index) => (
          <label key={option.key}>
            <input type="radio" name="exit" checked={index === chosen} onChange={() => choose(index)} />
            {option.title.replace(/^The /, 'the ')}
          </label>
        ))}
      </fieldset>
      <button className="stitched danger" onClick={toggle}>{pulled ? 'Put it back' : 'Pull the rug'}</button>
      <div className="aftermath" aria-live="polite" data-on={pulled}>
        {pulled && (
          <p>
            {exit.price_drop > 0 && (
              <>
                The price falls <strong><CountUp key={`p${chosen}`} to={Math.round(exit.price_drop * 100)} duration={1.8} trigger="load" suffix="%" /></strong>.{' '}
              </>
            )}
            <strong><CountUp key={`m${chosen}`} to={Math.round(exit.money_out * 100)} duration={1.8} trigger="load" suffix="%" /></strong>{' '}
            of the pool&rsquo;s money leaves{exit.usd_out ? `, about ${dollars(exit.usd_out)}` : ''}.
            <small>Computed from the pool, before fees and without new buyers.</small>
          </p>
        )}
      </div>
    </div>
  );
}

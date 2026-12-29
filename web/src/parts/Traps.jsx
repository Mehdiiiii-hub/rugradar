import { useEffect, useState } from 'react';

import { getTraps } from '../api.js';

const FAMILIES = {
  TKN: ['The token itself', 'Powers written into the token, that its creator can use on you.'],
  NAM: ['Its name', 'Who it pretends to be.'],
  LCH: ['Its launch', 'Who was there before everyone else.'],
  HLD: ['Its holders', 'Who can crash the price by selling.'],
  LIQ: ['Its money', 'Who can empty the pool, and whether there is anything in it.']
};

export default function Traps() {
  const [traps, setTraps] = useState([]);
  useEffect(() => {
    getTraps().then(setTraps).catch(() => {});
  }, []);

  return (
    <section className="traps" id="traps">
      <div className="inner">
        <h2>{traps.length || ''} traps, explained</h2>
        <p className="lead">Every rule RugRadar applies, how the trick works and when the signal is wrong.</p>
        {Object.entries(FAMILIES).map(([prefix, [title, text]]) => (
          <div className="family" key={prefix}>
            <header>
              <h3>{title}</h3>
              <p>{text}</p>
            </header>
            <div>
              {traps.filter(t => t.id.startsWith(prefix)).map(t => (
                <details key={t.id}>
                  <summary>{t.title}</summary>
                  <p>{t.trick}</p>
                  <p><b>What RugRadar reads.</b> {t.reads}</p>
                  <p><b>When it is wrong.</b> {t.limits}</p>
                  <p><b>Check by hand.</b> {t.by_hand}</p>
                  <p className="hint">In the terminal: <code>python -m rugradar explain {t.id}</code></p>
                </details>
              ))}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

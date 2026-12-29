import { useGSAP } from '@gsap/react';
import gsap from 'gsap';
import { useMemo, useRef } from 'react';

import { ago, percent, reducedMotion, short, solscan } from '../format.js';

const ROW = 34;
const SOURCE = {
  creator: 'the creator',
  wallet: 'private wallet',
  service: 'exchange or service',
  old: 'too old to trace',
  none: 'source not found'
};

/** The money behind the launch: a thread from each wallet back to who paid for it. */
export default function Insiders({ launch, onFocus }) {
  const root = useRef(null);
  const { groups, rows, height } = useMemo(() => layout(launch.insiders), [launch]);
  const shared = groups.filter(g => g.suspect);
  const bought = launch.insiders.reduce((sum, i) => sum + i.bought, 0);
  const holds = launch.insiders.reduce((sum, i) => sum + Math.min(i.holds, i.bought), 0);

  useGSAP(() => {
    if (reducedMotion()) return;
    const start = { trigger: root.current, start: 'top 75%', once: true };
    gsap.from('.money path', { strokeDashoffset: 1, duration: 1.1, stagger: 0.07, ease: 'power2.inOut', scrollTrigger: start });
    gsap.from('.money .kept', { scaleX: 0, duration: 0.8, stagger: 0.05, delay: 0.7, ease: 'power2.out', scrollTrigger: start });
  }, { scope: root });

  return (
    <section ref={root}>
      <h3>Who paid for the launch wallets</h3>
      <p>
        {launch.insiders.length} {launch.insiders.length > 1 ? 'wallets' : 'wallet'} bought {percent(bought)} of the
        supply in the very block the token was created. {shared.length > 0
          ? `${count(shared)} got their first SOL from the same place.`
          : launch.insiders.length > 1 && 'They do not share a private source of money.'}{' '}
        {launch.insiders.length > 1 ? 'They still hold' : 'It still holds'} {percent(bought ? holds / bought : 0)} of
        what {launch.insiders.length > 1 ? 'they' : 'it'} bought.
      </p>
      <svg className="money" viewBox={`0 0 560 ${height}`} role="group" aria-label="Launch wallets and who funded them. The same data is in the report.">
        {rows.map(({ insider, y, group }) => (
          <path
            key={insider.wallet}
            d={`M150 ${group.y} C 235 ${group.y}, 225 ${y}, 310 ${y}`}
            pathLength="1"
            strokeDasharray="1"
            strokeWidth={Math.max(1.5, insider.bought * 160)}
            data-suspect={group.suspect}
          />
        ))}
        {groups.map(group => (
          <Source key={group.key} group={group} onFocus={onFocus}>
            <rect className="source" x="0" y={group.y - 21} width="150" height="42" data-suspect={group.suspect} />
            <text x="10" y={group.y - 3}>{group.funder ? short(group.funder) : `${group.wallets.length} ${group.wallets.length > 1 ? 'wallets' : 'wallet'}`}</text>
            <text className="small" x="10" y={group.y + 12}>{SOURCE[group.kind] ?? `busy, ${ago(0, group.age)} old`}</text>
          </Source>
        ))}
        {rows.map(({ insider, y }) => (
          <a
            key={insider.wallet}
            href={solscan(insider.wallet)}
            target="_blank"
            rel="noreferrer"
            onPointerEnter={() => onFocus([insider.wallet])}
            onPointerLeave={() => onFocus(null)}
          >
            <text x="314" y={y + 4}>{short(insider.wallet)}</text>
            <rect className="track" x="410" y={y - 5} width="90" height="10" />
            <rect className="kept" x="410" y={y - 5} height="10" width={90 * Math.min(1, insider.bought ? insider.holds / insider.bought : 0)} />
            <text className="small" x="508" y={y + 4}>{percent(insider.bought, 1)}</text>
          </a>
        ))}
      </svg>
      {groups.filter(g => g.kind === 'new hub').map(group => (
        <p key={group.key}>
          {short(group.funder)} pays as many wallets as an exchange would, but it was only {ago(0, group.age)} old when
          it paid {group.wallets.length > 1 ? 'the first of these' : 'this one'}. It can be a service that opened a new
          address, or one person running many wallets. The chain alone cannot tell.
        </p>
      ))}
      <p className="hint">
        The bar shows how much each wallet still holds of what it bought at launch. RugRadar looks one step back:
        a longer chain of transfers would escape it.
      </p>
    </section>
  );
}

/** The box of a funder, linked to the explorer when its address is known. */
function Source({ group, onFocus, children }) {
  const pointer = { onPointerEnter: () => onFocus(group.wallets), onPointerLeave: () => onFocus(null) };
  if (!group.funder) return <g {...pointer}>{children}</g>;
  return <a href={solscan(group.funder)} target="_blank" rel="noreferrer" {...pointer}>{children}</a>;
}

const count = groups => {
  const wallets = groups.reduce((sum, g) => sum + g.wallets.length, 0);
  return wallets === 1 ? 'One of them' : `${wallets} of them`;
};

function layout(insiders) {
  const byKey = new Map();
  for (const insider of insiders) {
    const kind = insider.established ? 'old' : insider.funder ? insider.funderKind : 'none';
    const key = insider.funder || kind;
    if (!byKey.has(key)) byKey.set(key, { key, kind, funder: insider.funder, members: [] });
    byKey.get(key).members.push(insider);
  }
  const groups = [...byKey.values()].sort((a, b) => b.members.length - a.members.length);
  const rows = [];
  let y = 26;
  for (const group of groups) {
    const start = y;
    for (const insider of group.members) {
      rows.push({ insider, y, group });
      y += ROW;
    }
    // A source needs 50px of height, even with a single wallet.
    const used = Math.max(y - start, 50);
    group.y = start + (group.members.length - 1) * ROW / 2;
    group.wallets = group.members.map(i => i.wallet);
    group.age = group.members[0].funderAge ?? 0;
    group.suspect = group.kind === 'creator' || (['wallet', 'new hub'].includes(group.kind) && group.members.length > 2);
    y = start + used + 6;
  }
  return { groups, rows, height: y };
}

import { useGSAP } from '@gsap/react';
import gsap from 'gsap';
import { useRef } from 'react';

import DecryptedText from '../bits/DecryptedText.jsx';
import { ago, dollars, percent, reducedMotion, short, solscan, when } from '../format.js';
import Insiders from './Insiders.jsx';
import Report from './Report.jsx';

const SEVERITIES = ['Critical', 'High', 'Medium'];

export default function Analysis({ analysis, source, file, onFocus }) {
  const { verdict, counts, findings, controllers, launch, changes, market, holders } = analysis;
  const missing = analysis.checks.filter(c => c.status === 'missing');

  return (
    <article className="analysis">
      <Verdict analysis={analysis} />

      {!analysis.intact && (
        <p className="problem" role="alert">
          This case file was modified after the scan: its content no longer matches its fingerprint.
        </p>
      )}
      <dl className="figures">
        {SEVERITIES.map(level => (
          <div key={level} data-severity={level}>
            <dt>{level}</dt>
            <dd data-none={counts[level] === 0 || undefined}>{counts[level]}</dd>
          </div>
        ))}
        {market.liquidityUsd > 0 && <div><dt>Liquidity</dt><dd>{dollars(market.liquidityUsd)}</dd></div>}
        {market.marketCapUsd > 0 && <div><dt>Market cap</dt><dd>{dollars(market.marketCapUsd)}</dd></div>}
      </dl>

      {missing.length > 0 && (
        <section>
          <h3>What could not be checked</h3>
          <ul className="notes">
            {missing.map(c => <li key={c.key}><b>{c.label}.</b> {c.note}</li>)}
          </ul>
        </section>
      )}

      {changes && (
        <section>
          <h3>Since the scan {ago(analysis.previousAt, analysis.scannedAt)} earlier</h3>
          {changes.length ? (
            <ul className="notes">
              {changes.map(c => <li key={c.text} data-direction={c.direction}>{c.text}</li>)}
            </ul>
          ) : (
            <p>Nothing significant moved.</p>
          )}
        </section>
      )}

      <section>
        <h3>{findings.length ? 'Findings' : 'No known trap matched'}</h3>
        {findings.length === 0 && (
          <p>That is not the same as safe. A token without any trap can still go to zero.</p>
        )}
        <div className="findings">
          {findings.map((f, index) => (
            <details
              key={f.id}
              name="finding"
              open={index === 0}
              data-severity={f.severity}
              onPointerEnter={() => onFocus(f.who)}
              onPointerLeave={() => onFocus(null)}
            >
              <summary>
                <span className="severity">{f.severity}</span>
                {f.title}
              </summary>
              <p className="evidence"><Evidence text={f.evidence} /></p>
              <p>{f.trick}</p>
              <p>
                <b>Check by hand.</b> {f.byHand}
                {f.who.length > 0 && f.who.length < 4 && (
                  <>
                    {' '}Start here:{' '}
                    {f.who.map((address, n) => (
                      <span key={address}>{n > 0 && ', '}<a href={solscan(address)} target="_blank" rel="noreferrer">{short(address)}</a></span>
                    ))}.
                  </>
                )}
              </p>
              <p className="hint">
                {f.confidence}. {f.limits}
                {f.aadapt.length > 0 && (
                  <>
                    {' '}Closest MITRE AADAPT technique:{' '}
                    <a href={`https://aadapt.mitre.org/techniques/${f.aadapt[0]}/`} target="_blank" rel="noreferrer">
                      {f.aadapt[0]}
                    </a>.
                  </>
                )}
              </p>
            </details>
          ))}
        </div>
      </section>

      {launch?.insiders.length > 0 && <Insiders launch={launch} onFocus={onFocus} />}

      {controllers.length > 0 && (
        <section>
          <h3>What each address can do</h3>
          <ul className="controllers">
            {controllers.map(c => (
              <li key={c.address} onPointerEnter={() => onFocus([c.address])} onPointerLeave={() => onFocus(null)}>
                <Address value={c.address} />{' '}
                {!c.isWallet && <span className="hint">(program or multisig)</span>}
                <p>{list(c.powers)}</p>
              </li>
            ))}
          </ul>
        </section>
      )}

      {holders.length > 0 && (
        <details className="table">
          <summary>All holders read from the chain</summary>
          <table>
            <thead><tr><th scope="col">Owner</th><th scope="col">Type</th><th scope="col">Share</th></tr></thead>
            <tbody>
              {holders.map(h => (
                <tr key={h.owner}>
                  <td><Address value={h.owner} /></td>
                  <td>{h.label || h.kind}{h.frozen && ', frozen'}</td>
                  <td>{percent(h.share, 2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      )}

      {file && <Report source={source} file={file} />}
    </article>
  );
}

function Verdict({ analysis }) {
  const word = useRef(null);
  // The letters are cross-stitches: the verdict starts as loose thread and tightens.
  useGSAP(() => {
    if (reducedMotion()) return;
    gsap.fromTo(
      word.current,
      { '--weight': 100 },
      { '--weight': 700, duration: 1.3, ease: 'power3.out' }
    );
  });
  return (
    <div className="verdict" data-level={analysis.verdict.level}>
      <h2>
        {analysis.symbol || 'No symbol'}
        {analysis.name && analysis.name !== analysis.symbol && <span>{analysis.name}</span>}
      </h2>
      <p className="mint">
        <DecryptedText
          text={analysis.mint}
          animateOn="view"
          sequential
          speed={18}
          characters="123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
          encryptedClassName="scrambled"
        />
      </p>
      <p className="level" ref={word}>{sentence(analysis.verdict.level)}</p>
      <p className="reason">{analysis.verdict.reason}.</p>
      <p className="hint">
        {analysis.synthetic
          ? 'Invented token, built to show the detection. It does not exist on Solana.'
          : `Read on ${when(analysis.scannedAt)}. Only the address identifies a token: anyone can copy a name.`}
      </p>
    </div>
  );
}

/** Evidence as written by the rules, with its addresses turned into links. */
function Evidence({ text }) {
  return text.split(/([1-9A-HJ-NP-Za-km-z]{32,44})/).map((part, index) =>
    index % 2 ? <Address key={index} value={part} /> : part
  );
}

export function Address({ value }) {
  return (
    <a className="address" href={solscan(value)} target="_blank" rel="noreferrer" title={value}>
      {short(value)}
    </a>
  );
}

const sentence = text => text.charAt(0) + text.slice(1).toLowerCase();
const list = items => {
  const text = items.length > 1 ? `${items.slice(0, -1).join(', ')} and ${items.at(-1)}` : items[0];
  return `${text.charAt(0).toUpperCase()}${text.slice(1)}.`;
};

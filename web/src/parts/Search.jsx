import { useState } from 'react';

const NAMES = {
  'honeypot.json': 'Honeypot',
  'bundled_launch.json': 'Bundled launch',
  'copycat.json': 'Copy of BONK',
  'liquidity_trap.json': 'Liquidity trap',
  'liquidity_trap_later.json': 'The same one, later',
  'no_trap.json': 'No trap found'
};

export default function Search({ status, samples, progress, error, compact, onScan, onOpen }) {
  const [mint, setMint] = useState('');
  const busy = progress !== null;
  const examples = Object.keys(NAMES).filter(file => samples.some(s => s.file === file));

  return (
    <div className={compact ? 'search is-compact' : 'search'}>
      {!compact && (
        <>
          <h1>Who can pull the rug?</h1>
          <p className="lead">
            Paste the address of a Solana token. RugRadar reads the chain, finds who could take the
            money out, and works out what would be left.
          </p>
        </>
      )}
      <form
        onSubmit={event => {
          event.preventDefault();
          onScan(mint);
        }}
      >
        <label htmlFor="mint">Token address</label>
        <div className="field">
          <input
            id="mint"
            value={mint}
            onChange={event => setMint(event.target.value)}
            placeholder="The address, not the name"
            autoComplete="off"
            spellCheck="false"
            required
          />
          <button className="stitched" disabled={busy || !status?.rpc}>{busy ? 'Scanning' : 'Scan'}</button>
        </div>
      </form>
      {error && <p className="problem" role="alert">{error}</p>}
      {status?.error && <p className="problem" role="alert">{status.error}</p>}
      {status?.publicRpc && !compact && (
        <p className="hint">
          You are on Solana&rsquo;s public endpoint, which does not list holders. Put a free provider key in
          the <code>.env</code> file for complete scans.
        </p>
      )}
      <div className="examples">
        <span id="examples">{compact ? 'Examples' : 'Or open an example'}</span>
        <ul aria-labelledby="examples">
          {examples.map(file => (
            <li key={file}>
              <button className="plain" disabled={busy} onClick={() => onOpen('samples', file)}>{NAMES[file]}</button>
            </li>
          ))}
        </ul>
      </div>
      {!compact && <p className="hint">Read-only. RugRadar never asks for a wallet, a key or a signature.</p>}
    </div>
  );
}

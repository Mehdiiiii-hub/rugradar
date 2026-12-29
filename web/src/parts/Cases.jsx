import { short, when } from '../format.js';

export default function Cases({ cases, onOpen, onUpload }) {
  return (
    <section className="band" id="cases">
      <div className="inner">
        <h2>Your cases</h2>
        {cases.length === 0 ? (
          <p>No scan yet. Every token you scan is kept here, so you can compare it with a later scan.</p>
        ) : (
          <ul className="cases">
            {cases.map(c => (
              <li key={c.file}>
                <button onClick={() => onOpen(c.source, c.file)}>
                  <strong>{c.symbol || short(c.mint)}</strong>
                  <span data-level={c.verdict}>{c.verdict.charAt(0) + c.verdict.slice(1).toLowerCase()}</span>
                  <time>{when(c.scannedAt)}</time>
                </button>
              </li>
            ))}
          </ul>
        )}
        <label className="upload">
          Open a case file
          <input
            type="file"
            accept=".json,application/json"
            onChange={event => {
              const [file] = event.target.files;
              if (file) onUpload(file);
              event.target.value = '';
            }}
          />
        </label>
      </div>
    </section>
  );
}

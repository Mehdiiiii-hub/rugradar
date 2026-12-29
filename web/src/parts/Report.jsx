import { useState } from 'react';

import { getReport } from '../api.js';

export default function Report({ source, file }) {
  const [withAi, setWithAi] = useState(true);
  const [state, setState] = useState({ step: 'idle' });

  const write = async () => {
    setState({ step: 'writing' });
    try {
      setState({ step: 'done', ...(await getReport(source, file, withAi)) });
    } catch (problem) {
      setState({ step: 'failed', message: problem.message });
    }
  };
  const download = () => {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([state.markdown], { type: 'text/markdown' }));
    link.download = file.replace(/\.json$/, '.md');
    link.click();
    URL.revokeObjectURL(link.href);
  };

  return (
    <section>
      <h3>Report</h3>
      <label className="check">
        <input type="checkbox" checked={withAi} onChange={event => setWithAi(event.target.checked)} />
        Add an explanation by your local model (Ollama)
      </label>
      <div className="actions">
        <button className="stitched" onClick={write} disabled={state.step === 'writing'}>
          {state.step === 'writing' ? 'Writing the report' : 'Write the report'}
        </button>
        {state.step === 'done' && <button className="plain" onClick={download}>Download it (.md)</button>}
      </div>
      <div aria-live="polite">
        {state.step === 'failed' && <p className="problem">{state.message}</p>}
        {state.aiError && <p className="hint">Written without the explanation. {state.aiError}</p>}
        {state.briefing && (
          <div className="briefing">
            {state.briefing.text.split('\n').filter(Boolean).map((line, index) =>
              line.startsWith('#') ? <h4 key={index}>{line.replace(/^#+\s*/, '')}</h4> : <p key={index}>{line}</p>
            )}
            {state.briefing.warnings.length > 0 ? (
              <>
                <h4>Not supported by the evidence</h4>
                <ul className="notes">{state.briefing.warnings.map(w => <li key={w} data-direction="worse">{w}</li>)}</ul>
              </>
            ) : (
              <p className="hint">Every number, address and finding above was checked against the evidence.</p>
            )}
            <p className="hint">
              Written by {state.briefing.model}, on this computer.
              {state.briefing.rewritten && ' Its first version did not match the evidence, so it had to write it again.'}
              {state.briefing.onCpu && ' The graphics card had no free memory, so it ran on the processor, which is slower.'}
            </p>
          </div>
        )}
      </div>
    </section>
  );
}

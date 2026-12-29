import { useCallback, useEffect, useState } from 'react';

import { getCase, getCases, getStatus, openCase, scan } from './api.js';
import Analysis from './parts/Analysis.jsx';
import Cases from './parts/Cases.jsx';
import Ending from './parts/Ending.jsx';
import Loom from './parts/Loom.jsx';
import Search from './parts/Search.jsx';
import Story from './parts/Story.jsx';
import Traps from './parts/Traps.jsx';

export default function App() {
  const [status, setStatus] = useState(null);
  const [cases, setCases] = useState({ samples: [], cases: [] });
  const [current, setCurrent] = useState(null); // { analysis, source, file }
  const [example, setExample] = useState(null); // the rug shown before any scan
  const [progress, setProgress] = useState(null);
  const [error, setError] = useState('');
  const [focused, setFocused] = useState(null);
  const busy = progress !== null;

  const refresh = useCallback(() => getCases().then(setCases), []);

  useEffect(() => {
    getStatus().then(setStatus).catch(() => setError('The RugRadar server is not answering. Start it again.'));
    // The sections did not exist yet when the browser looked for the one in the address.
    const arrive = () => document.getElementById(window.location.hash.slice(1))?.scrollIntoView();
    refresh().catch(() => {}).finally(() => requestAnimationFrame(arrive));
    getCase('samples', 'bundled_launch.json').then(setExample).catch(() => {});
  }, [refresh]);

  const run = async task => {
    setError('');
    setFocused(null);
    window.scrollTo({ top: 0, behavior: 'instant' });
    try {
      setCurrent(await task());
    } catch (problem) {
      setError(problem.message);
    } finally {
      setProgress(null);
    }
  };

  const open = (source, file) =>
    run(async () => ({ analysis: await getCase(source, file), source, file }));

  const upload = file =>
    run(async () => {
      let data;
      try {
        data = JSON.parse(await file.text());
      } catch {
        throw new Error('This file is not a RugRadar case. Choose a .json file from the cases folder.');
      }
      return { analysis: await openCase(data) };
    });

  const start = mint =>
    run(async () => {
      setCurrent(null);
      setProgress({});
      const result = await scan(mint, (check, state) => setProgress(p => ({ ...p, [check]: state })));
      refresh().catch(() => {});
      return { ...result, source: 'cases' };
    });

  const analysis = current?.analysis;
  return (
    <>
      <header className="bar">
        <a className="brand" href="#top">RugRadar</a>
        <nav aria-label="Sections">
          <a href="#cases">Cases</a>
          <a href="#story">How it happens</a>
          <a href="#traps">Traps</a>
        </nav>
      </header>
      <main>
        <section className="workbench" id="top">
          <div className="reading">
            <Search
              status={status}
              samples={cases.samples}
              progress={progress}
              error={error}
              compact={Boolean(analysis)}
              onScan={start}
              onOpen={open}
            />
            {analysis && !busy && <Analysis key={analysis.sha256} {...current} onFocus={setFocused} />}
          </div>
          <Loom
            analysis={analysis ?? (busy ? null : example)}
            isExample={!analysis}
            progress={progress}
            checks={status?.checks ?? []}
            focused={focused}
          />
        </section>
        <Cases cases={cases.cases} onOpen={open} onUpload={upload} />
        <Story example={example} />
        <Traps />
        <Ending />
      </main>
    </>
  );
}

import Threads from '../bits/Threads.jsx';
import { reducedMotion } from '../format.js';

export default function Ending() {
  return (
    <footer className="ending">
      <div className="loose" aria-hidden="true">
        <Threads color="#efe6d0" accentColor="#d8432f" lineCount={70} thickness={0.5} softness={0.8} angle={-6} amplitude={1.5} fade={0.25} paused={reducedMotion()} />
      </div>
      <div className="inner">
        <h2>A clean rug can still unravel</h2>
        <p>
          RugRadar describes how a token is built. It never says that one is safe, it is not investment advice, and
          a flagged token is not proof of fraud.
        </p>
        <p className="hint">
          Built by Mehdi Guellaf, cybersecurity student at ESILV. On-chain sibling of{' '}
          <a href="https://github.com/Mehdiiiii-hub/cybersoc-ai" target="_blank" rel="noreferrer">CyberSOC AI</a> and{' '}
          <a href="https://github.com/Mehdiiiii-hub/ai-recon-assistant" target="_blank" rel="noreferrer">AI Recon Assistant</a>.
        </p>
      </div>
    </footer>
  );
}

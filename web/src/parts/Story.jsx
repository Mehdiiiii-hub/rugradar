import { useGSAP } from '@gsap/react';
import gsap from 'gsap';
import { useRef } from 'react';

import { reducedMotion } from '../format.js';
import { Rug, threadsOf } from '../rug.js';

const STUDY = 'https://arxiv.org/abs/2603.24625';
const PINE = 'https://pineanalytics.substack.com/p/exit-liquidity-machines';

/** The four acts of a rug pull. The rug follows the scroll. */
export default function Story({ example }) {
  const root = useRef(null);
  const canvas = useRef(null);

  useGSAP(() => {
    if (!example) return undefined;
    const rug = new Rug(canvas.current);
    const threads = threadsOf(example);
    rug.setThreads(threads);
    const insiders = threads.filter(t => t.role === 'launch' || t.role === 'creator').map(t => t.owner);
    rug.pulledOwners = new Set(insiders);
    if (reducedMotion()) {
      rug.set({ woven: 1, dyed: 1, pulled: 1 });
      return () => rug.destroy();
    }
    const redraw = () => (rug.dirty = true);
    gsap
      .timeline({
        defaults: { ease: 'none', onUpdate: redraw },
        scrollTrigger: { trigger: '.acts', start: 'top 60%', end: 'bottom 85%', scrub: 0.6 }
      })
      .to(rug.state, { woven: 1, duration: 1 })
      .to(rug.state, { dyed: rug.reach(['creator', 'launch']), duration: 1 })
      .to(rug.state, { dyed: 1, duration: 1 })
      .to(rug.state, { pulled: 1, duration: 1 });
    return () => rug.destroy();
  }, { scope: root, dependencies: [example] });

  return (
    <section className="story" id="story" ref={root}>
      <div className="stage"><canvas ref={canvas} role="img" aria-label="A rug being woven, dyed, then pulled apart" /></div>
      <ol className="acts">
        <li>
          <h2>First, weave something</h2>
          <p>
            Creating a token takes a few clicks. The name and the picture can be anyone&rsquo;s: in one study of
            Solana scams, <a href={STUDY} target="_blank" rel="noreferrer">1,030 tokens</a> imitated a known token
            or brand.
          </p>
        </li>
        <li>
          <h2>Dress it with friends</h2>
          <p>
            Several wallets buy in the same block as the launch, before anyone can know it exists. They look like
            strangers. When the creator had paid for them, <a href={PINE} target="_blank" rel="noreferrer">87% of
            these purchases</a> ended in profit.
          </p>
        </li>
        <li>
          <h2>Let people walk in</h2>
          <p>
            The chart rises and the crowd arrives. Every purchase adds money to the pool, and the insiders hold the
            right to take it out: their tokens, or the pool itself.
          </p>
        </li>
        <li>
          <h2>Pull</h2>
          <p>
            Of <a href={STUDY} target="_blank" rel="noreferrer">117 rug pulls</a> checked by hand, 89 were insiders
            selling, 26 took the liquidity back and 2 froze their victims. Half of all those detected were over in
            less than an hour.
          </p>
        </li>
      </ol>
    </section>
  );
}

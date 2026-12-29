import 'lenis/dist/lenis.css';
import './fonts.css';
import './style.css';

import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { useGSAP } from '@gsap/react';
import Lenis from 'lenis';
import { createRoot } from 'react-dom/client';

import App from './App.jsx';
import { reducedMotion } from './format.js';

gsap.registerPlugin(ScrollTrigger, useGSAP);

// Lenis smooths the wheel, GSAP owns the clock: one loop drives both, so what is
// tied to the scroll never drifts from it.
if (!reducedMotion()) {
  const lenis = new Lenis({ anchors: true, autoRaf: false });
  lenis.on('scroll', ScrollTrigger.update);
  gsap.ticker.add(time => lenis.raf(time * 1000));
  gsap.ticker.lagSmoothing(0);
}

// Opening an analysis pushes the story down the page: measure again when it settles.
let settling;
new ResizeObserver(() => {
  clearTimeout(settling);
  settling = setTimeout(() => ScrollTrigger.refresh(), 200);
}).observe(document.body);

createRoot(document.getElementById('root')).render(<App />);

import React, { useState, useRef, useEffect } from 'react';
import { GUIDE, CIN } from '../services/scenarios';
import { RobotScene, CinemaScene } from '../three';

export default function RobotGuidePage({ onLaunch, onHome }) {
  const [i, setI] = useState(0);
  const [n, setN] = useState(0);
  const [auto, setAuto] = useState(false);
  const [voice, setVoice] = useState(false);

  const st = useRef({ ty: false, sp: false });
  const vd = useRef(true);

  const [title, text, col] = GUIDE[i];

  useEffect(() => {
    const s = st.current;
    setN(0);
    s.ty = true;
    s.sp = false;
    vd.current = true;
    let k = 0;
    const iv = setInterval(() => {
      k += 2;
      setN(k);
      if (k >= text.length) {
        clearInterval(iv);
        s.ty = false;
      }
    }, 22);

    if (voice && window.speechSynthesis) {
      window.speechSynthesis.cancel();
      vd.current = false;
      s.sp = true;
      const u = new SpeechSynthesisUtterance(`${title}. ${text}`);
      u.onend = u.onerror = () => {
        vd.current = true;
        s.sp = false;
      };
      window.speechSynthesis.speak(u);
    }
    return () => clearInterval(iv);
  }, [i, voice, title, text]);

  useEffect(() => {
    if (!auto || n < text.length) return;
    let t;
    const chk = () => {
      if (vd.current) setI(x => Math.min(x + 1, GUIDE.length - 1));
      else t = setTimeout(chk, 400);
    };
    t = setTimeout(chk, voice ? 700 : 3500);
    return () => clearTimeout(t);
  }, [auto, n, text.length, voice]);

  useEffect(() => {
    return () => {
      if (window.speechSynthesis) window.speechSynthesis.cancel();
    };
  }, []);

  const isTalking = n < text.length || !vd.current;

  return (
    <div className="guide">
      <RobotScene currentStepIndex={i} isTalking={isTalking} col={col} />
      <div className="gr">
        <div className="eyebrow">WHAT AEGIS DOES</div>
        <CinemaScene cin={CIN[i]} />
        <h3 style={{ color: col, fontSize: 22, marginBottom: 10 }}>{title}</h3>
        <div className="say">
          {text.slice(0, n)}
          <span style={{ opacity: 0.6 }}>{n < text.length ? '|' : ''}</span>
        </div>
        <div className="dots">
          {GUIDE.map((_, k) => (
            <i
              key={k}
              className={k <= i ? 'on' : ''}
              onClick={() => setI(k)}
              style={{ cursor: 'pointer' }}
            />
          ))}
        </div>
        <div className="row" style={{ justifyContent: 'flex-start' }}>
          <button className="btn" disabled={i === 0} onClick={() => setI(i - 1)}>
            Back
          </button>
          {i < GUIDE.length - 1 ? (
            <button className="btn" onClick={() => setI(i + 1)}>
              Next
            </button>
          ) : (
            <button className="btn red" onClick={onLaunch}>
              Launch Command Center
            </button>
          )}
          <button className="btn" onClick={() => setAuto(a => !a)}>
            {auto ? 'Stop auto-play' : 'Auto-play'}
          </button>
          <button
            className="btn"
            onClick={() =>
              setVoice(v => {
                if (v && window.speechSynthesis) window.speechSynthesis.cancel();
                return !v;
              })
            }
          >
            {voice ? 'Voice on' : 'Voice off'}
          </button>
        </div>
      </div>
      <div className="row" style={{ position: 'absolute', top: 14, left: 14, zIndex: 3 }}>
        <button className="btn" onClick={onHome}>
          Home
        </button>
      </div>
    </div>
  );
}

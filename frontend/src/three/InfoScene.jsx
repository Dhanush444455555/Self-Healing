import React, { useRef, useEffect } from 'react';
import * as THREE from 'three';
import { INFO } from '../services/scenarios';

const wrap = (x, t, px, py, mw, lh) => {
  let l = '',
    y = py;
  for (const w of t.split(' ')) {
    const n = l + w + ' ';
    if (x.measureText(n).width > mw && l) {
      x.fillText(l, px, y);
      l = w + ' ';
      y += lh;
    } else l = n;
  }
  x.fillText(l, px, y);
  return y;
};

function tex(title, body, col, w, h, fs = 32, bs = 24) {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const x = c.getContext('2d');
  x.fillStyle = 'rgba(10,17,40,0.94)';
  x.fillRect(0, 0, w, h);
  x.strokeStyle = col;
  x.lineWidth = 4;
  x.strokeRect(6, 6, w - 12, h - 12);
  x.fillStyle = col;
  x.fillRect(6, 6, 10, h - 12);
  x.fillStyle = col;
  x.font = 'bold ' + fs + 'px Arial';
  const y = wrap(x, title, 36, 26 + fs, w - 72, fs + 6);
  x.fillStyle = '#d8e6f2';
  x.font = bs + 'px Arial';
  wrap(x, body, 36, y + bs + 16, w - 72, bs + 8);
  return new THREE.CanvasTexture(c);
}

export default function InfoScene() {
  const ref = useRef();
  useEffect(() => {
    const el = ref.current;
    let gl;
    try {
      gl = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    } catch (e) {
      el.innerHTML = '<div class="empty">WebGL unavailable on this device.</div>';
      return;
    }
    const W = () => el.clientWidth || 600,
      H = () => el.clientHeight || 400;
    gl.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
    gl.setSize(W(), H());
    el.appendChild(gl.domElement);

    const sc = new THREE.Scene(),
      cam = new THREE.PerspectiveCamera(50, W() / H(), 0.1, 100);
    cam.position.set(0, 0.5, 15);

    const grid = new THREE.GridHelper(50, 50, 0x0a8ba0, 0x0b2a4a);
    grid.position.y = -4.6;
    sc.add(grid);

    const core = new THREE.Mesh(
      new THREE.IcosahedronGeometry(1.3, 1),
      new THREE.MeshBasicMaterial({ color: 0x00e5ff, wireframe: true, transparent: true, opacity: 0.5 })
    );
    sc.add(core);

    const pp = [];
    for (let i = 0; i < 160; i++)
      pp.push((Math.random() - 0.5) * 26, (Math.random() - 0.5) * 12, (Math.random() - 0.5) * 26);
    const pg = new THREE.BufferGeometry();
    pg.setAttribute('position', new THREE.Float32BufferAttribute(pp, 3));
    sc.add(new THREE.Points(pg, new THREE.PointsMaterial({ color: 0x00e5ff, size: 0.06 })));

    const g = new THREE.Group();
    sc.add(g);
    const N = INFO.length,
      step = (Math.PI * 2) / N,
      R = 6;
    const ps = INFO.map(([t, b, c], i) => {
      const m = new THREE.Mesh(
        new THREE.PlaneGeometry(4.4, 2.75),
        new THREE.MeshBasicMaterial({ map: tex(t, b, c, 640, 400), transparent: true })
      );
      m.position.set(Math.sin(i * step) * R, 0, Math.cos(i * step) * R);
      m.rotation.y = i * step;
      g.add(m);
      return m;
    });

    const flat = (t, b, c, w, h, y, fs) => {
      const m = new THREE.Mesh(
        new THREE.PlaneGeometry(w, h),
        new THREE.MeshBasicMaterial({ map: tex(t, b, c, w * 140, h * 140, fs), transparent: true })
      );
      m.position.set(0, y, 0);
      sc.add(m);
    };

    flat(
      'WHAT AEGIS DOES',
      'An autonomous reliability engineer for AI agents: it tests a workflow, finds why it broke, fixes it safely and proves the fix works before it goes live.',
      '#00e5ff',
      9,
      1.7,
      3.5,
      50
    );
    flat(
      'Proven with numbers',
      'Mean Time to Diagnosis, Patch Pass Rate and Guardrail Catch Rate show the improvement. Drag to turn the ring. Click a panel to bring it forward.',
      '#8b5cf6',
      9,
      1.4,
      -3.3,
      30
    );

    const ray = new THREE.Raycaster(),
      mv = new THREE.Vector2(),
      cv = gl.domElement;
    let down = null,
      moved = 0,
      k = 0,
      last = performance.now();

    cv.onpointerdown = e => {
      down = e.clientX;
      moved = 0;
      last = performance.now();
    };
    cv.onpointermove = e => {
      if (down != null) {
        const dx = e.clientX - down;
        g.rotation.y += dx * 0.008;
        moved += Math.abs(dx);
        down = e.clientX;
        last = performance.now();
      }
    };
    cv.onpointerup = e => {
      down = null;
      last = performance.now();
      k = Math.round(-g.rotation.y / step);
      if (moved < 4) {
        const r = cv.getBoundingClientRect();
        mv.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
        ray.setFromCamera(mv, cam);
        const h = ray.intersectObjects(ps)[0];
        if (h) {
          const i = ps.indexOf(h.object);
          k += ((((i - k) % N) + N + N / 2) % N) - N / 2;
        }
      }
    };

    let raf;
    const tick = () => {
      raf = requestAnimationFrame(tick);
      core.rotation.y += 0.006;
      core.rotation.x += 0.004;
      if (down == null) {
        if (performance.now() - last > 7000) {
          k++;
          last = performance.now();
        }
        g.rotation.y += (-k * step - g.rotation.y) * 0.07;
      }
      ps.forEach((m, i) => {
        const f = Math.max(0, Math.cos(i * step + g.rotation.y));
        m.material.opacity = 0.3 + 0.7 * f * f;
        m.scale.setScalar(1 + 0.18 * Math.pow(f, 6));
      });
      gl.render(sc, cam);
    };
    tick();

    const rs = () => {
      gl.setSize(W(), H());
      cam.aspect = W() / H();
      cam.updateProjectionMatrix();
    };
    window.addEventListener('resize', rs);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener('resize', rs);
      gl.dispose();
      el.innerHTML = '';
    };
  }, []);

  return <div ref={ref} style={{ position: 'absolute', inset: 0, touchAction: 'none' }} />;
}

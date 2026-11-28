import React, { useRef, useEffect, useMemo } from 'react';
import * as THREE from 'three';
import { NODES, COL } from '../services/constants';
import { NP, createLabelSprite, lp } from './threeUtils';
import { FR } from '../services/scenarios';

export default function CinemaScene({ cin }) {
  const ref = useRef();
  const cr = useRef();
  const frames = useMemo(() => FR(cin.ev), [cin]);
  cr.current = { cin, fr: frames };

  useEffect(() => {
    const el = ref.current;
    let gl;
    try {
      gl = new THREE.WebGLRenderer({ antialias: true });
    } catch (e) {
      el.innerHTML = '<div class="empty">WebGL unavailable on this device.</div>';
      return;
    }

    const W = () => el.clientWidth || 600;
    const H = () => el.clientHeight || 300;

    gl.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
    gl.setSize(W(), H());
    el.appendChild(gl.domElement);

    const sc = new THREE.Scene();
    const cam = new THREE.PerspectiveCamera(45, W() / H(), 0.1, 80);
    cam.position.set(0, 1.4, 14);
    sc.fog = new THREE.Fog(0x05060a, 12, 32);

    const grid = new THREE.GridHelper(70, 70, 0x0a8ba0, 0x0b2a4a);
    grid.position.y = -1.7;
    sc.add(grid);

    sc.add(new THREE.AmbientLight(0xffffff, 0.5));
    const L = new THREE.PointLight(0x00e5ff, 2.5, 30);
    L.position.set(0, 4, 5);
    sc.add(L);

    const ms = NODES.map((n, i) => {
      const m = new THREE.Mesh(
        new THREE.OctahedronGeometry(0.45),
        new THREE.MeshStandardMaterial({ color: 0x3b4a63, emissive: 0x3b4a63 })
      );
      m.position.copy(NP[i]);
      sc.add(m);

      const l = createLabelSprite(n.label);
      l.position.set(NP[i].x, NP[i].y - 0.9, NP[i].z);
      sc.add(l);
      return m;
    });

    const lines = [];
    const flows = [];
    for (let i = 0; i < 9; i++) {
      const l = new THREE.Line(
        new THREE.BufferGeometry().setFromPoints([NP[i], NP[i + 1]]),
        new THREE.LineBasicMaterial({ color: 0x1b2a44 })
      );
      sc.add(l);
      lines.push(l);

      const f = new THREE.Mesh(
        new THREE.SphereGeometry(0.09, 8, 8),
        new THREE.MeshBasicMaterial({ color: 0x00e5ff })
      );
      f.visible = false;
      sc.add(f);
      flows.push(f);
    }

    let fi = 0;
    let ft = performance.now();
    let last = null;
    let flash = 0;
    let pf = false;
    let raf;

    const tick = () => {
      raf = requestAnimationFrame(tick);
      const now = performance.now();
      const t = now / 1000;
      const { cin: curCin, fr } = cr.current;

      if (last !== curCin) {
        last = curCin;
        fi = 0;
        ft = now;
      }

      if (now - ft > (fi >= fr.length - 1 ? 2400 : 800)) {
        fi = (fi + 1) % fr.length;
        ft = now;
      }

      const nd = fr[Math.min(fi, fr.length - 1)];
      const bad = Object.values(nd).some(n => n.status === 'failed');

      if (bad && !pf) flash = 1;
      pf = bad;
      flash *= 0.94;

      gl.setClearColor(bad ? 0x1c060a : 0x05060a, 1);
      L.color.set(bad ? 0xff2d3d : 0x00e5ff);

      ms.forEach((m, i) => {
        const s = nd[NODES[i].id].status;
        const c = new THREE.Color(COL[s]);
        m.material.color.copy(c);
        m.material.emissive.copy(c).multiplyScalar(s === 'pending' ? 0.15 : 0.9);
        m.scale.setScalar(s === 'running' || s === 'wait' ? 1.1 + Math.sin(t * 6) * 0.15 : 1);
        m.rotation.y += 0.02;
      });

      lines.forEach((l, i) => {
        const s = nd[NODES[i + 1].id].status;
        l.material.color.set(s === 'pending' ? 0x1b2a44 : COL[s]);
        flows[i].visible = s === 'running';
        if (s === 'running') flows[i].position.lerpVectors(NP[i], NP[i + 1], (t * 0.9) % 1);
      });

      const fx = (curCin.foc - 4.5) * 1.9;
      cam.position.x = lp(cam.position.x, fx + Math.sin(t * 0.4) * 1.2, 0.04) + Math.sin(t * 70) * 0.06 * flash;
      cam.position.y = lp(cam.position.y, 1.4 + Math.sin(t * 0.3) * 0.4, 0.04);
      cam.position.z = lp(cam.position.z, curCin.z, 0.04);
      cam.lookAt(fx, 0, 0);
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

  return (
    <div className="cin">
      <div ref={ref} style={{ position: 'absolute', inset: 0 }} />
      <i className="bar" style={{ top: 0 }} />
      <i className="bar" style={{ bottom: 0 }} />
      <div className="sub">{cin.cap}</div>
    </div>
  );
}

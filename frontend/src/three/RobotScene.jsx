import React, { useRef, useEffect } from 'react';
import * as THREE from 'three';
import { PRE } from '../services/scenarios';
import { lp } from './threeUtils';

export default function RobotScene({ currentStepIndex, isTalking, col = '#00e5ff' }) {
  const ref = useRef();
  const st = useRef({ i: currentStepIndex, talk: isTalking, col });
  st.current = { i: currentStepIndex, talk: isTalking, col };

  useEffect(() => {
    const el = ref.current;
    let gl;
    try {
      gl = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    } catch (e) {
      el.innerHTML = '<div class="empty">WebGL unavailable on this device.</div>';
      return;
    }

    const W = () => el.clientWidth || 500;
    const H = () => el.clientHeight || 500;

    gl.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
    gl.setSize(W(), H());
    el.appendChild(gl.domElement);

    const sc = new THREE.Scene();
    const cam = new THREE.PerspectiveCamera(36, W() / H(), 0.1, 50);
    cam.position.set(0, 0.6, 8);
    cam.lookAt(0, 0.3, 0);

    sc.add(new THREE.AmbientLight(0xffffff, 0.7));
    const dl = new THREE.DirectionalLight(0xffffff, 0.9);
    dl.position.set(3, 4, 6);
    sc.add(dl);

    const rim = new THREE.PointLight(0x00e5ff, 2.2, 20);
    rim.position.set(-4, 1, -2);
    sc.add(rim);

    const M = (c, o) => new THREE.MeshStandardMaterial({ color: c, metalness: 0.55, roughness: 0.35, ...o });
    const metal = M(0xd5dde8);
    const dark = M(0x141a2e, { metalness: 0.3, roughness: 0.5 });
    const glow = new THREE.MeshStandardMaterial({
      color: 0x00e5ff,
      emissive: 0x00e5ff,
      emissiveIntensity: 1.4
    });

    const add = (p, geo, mat, x, y, z) => {
      const m = new THREE.Mesh(geo, mat);
      m.position.set(x, y, z);
      p.add(m);
      return m;
    };

    const bot = new THREE.Group();
    sc.add(bot);

    const body = add(bot, new THREE.SphereGeometry(1.35, 32, 24), metal, 0, -1.1, 0);
    body.scale.set(1, 0.9, 0.8);

    const chest = add(bot, new THREE.TorusGeometry(0.42, 0.07, 12, 32), glow, 0, -0.95, 1.05);
    const core = add(bot, new THREE.IcosahedronGeometry(0.2, 0), glow, 0, -0.95, 1.05);
    add(bot, new THREE.CylinderGeometry(0.28, 0.34, 0.4, 16), dark, 0, 0.2, 0);

    const head = new THREE.Group();
    head.position.y = 0.95;
    bot.add(head);

    add(head, new THREE.SphereGeometry(1, 32, 24), metal, 0, 0, 0).scale.set(1.15, 0.95, 0.95);
    add(head, new THREE.BoxGeometry(1.7, 0.62, 0.5), dark, 0, 0.05, 0.72);

    const eyes = new THREE.Group();
    head.add(eyes);
    add(eyes, new THREE.SphereGeometry(0.12, 16, 12), glow, -0.38, 0.14, 0.98);
    add(eyes, new THREE.SphereGeometry(0.12, 16, 12), glow, 0.38, 0.14, 0.98);

    const mouth = add(head, new THREE.BoxGeometry(0.5, 0.05, 0.05), glow, 0, -0.12, 0.98);

    [1, -1].forEach(s => {
      const e = add(head, new THREE.CylinderGeometry(0.24, 0.24, 0.2, 20), dark, s * 1.15, 0, 0);
      e.rotation.z = Math.PI / 2;
    });

    add(head, new THREE.CylinderGeometry(0.03, 0.03, 0.5, 8), metal, 0, 1.15, 0);
    add(head, new THREE.SphereGeometry(0.1, 16, 12), glow, 0, 1.45, 0);

    const arms = [1, -1].map(s => {
      const p = new THREE.Group();
      p.position.set(s * 1.5, -0.35, 0);
      bot.add(p);
      add(p, new THREE.SphereGeometry(0.28, 16, 12), dark, 0, 0, 0);
      add(p, new THREE.CylinderGeometry(0.16, 0.14, 0.9, 12), metal, 0, -0.5, 0);
      add(p, new THREE.SphereGeometry(0.24, 16, 12), dark, 0, -1.05, 0);
      return p;
    });

    const mouse = { x: 0, y: 0 };
    el.onpointermove = e => {
      const r = el.getBoundingClientRect();
      mouse.x = ((e.clientX - r.left) / r.width) * 2 - 1;
      mouse.y = ((e.clientY - r.top) / r.height) * 2 - 1;
    };

    const lerpVal = (a, b, k) => a + (b - a) * k;
    const cur = [
      [0, 0],
      [0, 0]
    ];
    let raf;

    const tick = () => {
      raf = requestAnimationFrame(tick);
      const t = performance.now() / 1000;
      const s = st.current;
      const talk = s.talk;
      const c = new THREE.Color(s.col || '#00e5ff');

      glow.color.lerp(c, 0.1);
      glow.emissive.lerp(c, 0.1);
      rim.color.lerp(c, 0.1);

      bot.position.y = -0.2 + Math.sin(t * 1.6) * 0.07;
      head.rotation.y = lerpVal(head.rotation.y, mouse.x * 0.45, 0.08);
      head.rotation.x = lerpVal(
        head.rotation.x,
        mouse.y * 0.25 + (talk ? Math.sin(t * 9) * 0.04 : 0),
        0.08
      );

      mouth.scale.y = talk ? 0.5 + Math.abs(Math.sin(t * 14)) * 4 : 0.8;
      eyes.scale.y = t % 3.6 < 0.12 ? 0.1 : 1;

      const g = PRE[(s.i || 0) % PRE.length](t);
      arms.forEach((a, k) => {
        cur[k][0] = lerpVal(cur[k][0], g[k][0], 0.07);
        cur[k][1] = lerpVal(cur[k][1], g[k][1], 0.07);
        a.rotation.set(cur[k][0], 0, cur[k][1]);
      });

      chest.rotation.z += 0.01;
      core.rotation.y += 0.03;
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

  return <div className="gl" ref={ref} />;
}

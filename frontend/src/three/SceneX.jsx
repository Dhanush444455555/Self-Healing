import React, { useRef, useEffect } from 'react';
import * as THREE from 'three';
import { NODES, COL } from '../services/constants';
import { CC, glowTex } from './threeUtils';

export default function SceneX({ nodes, onSelect, hero }) {
  const ref = useRef();
  const st = useRef();
  st.current = { nodes, onSelect };

  useEffect(() => {
    const el = ref.current;
    let gl;
    try {
      gl = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    } catch (e) {
      el.innerHTML = '<div class="empty">WebGL unavailable on this device.</div>';
      return;
    }

    const W = () => el.clientWidth || 600;
    const H = () => el.clientHeight || 400;

    gl.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.75));
    gl.setSize(W(), H());
    gl.toneMapping = THREE.ACESFilmicToneMapping;
    gl.toneMappingExposure = 1.15;
    gl.outputEncoding = THREE.sRGBEncoding;
    el.appendChild(gl.domElement);

    const sc = new THREE.Scene();
    const cam = new THREE.PerspectiveCamera(42, W() / H(), 0.1, 100);
    sc.fog = new THREE.FogExp2(0x03050a, 0.04);

    const GT = glowTex();
    const AD = THREE.AdditiveBlending;

    const spr = (c, s, o) => {
      const m = new THREE.Sprite(
        new THREE.SpriteMaterial({
          map: GT,
          color: c,
          blending: AD,
          transparent: true,
          depthWrite: false,
          opacity: o
        })
      );
      m.scale.set(s, s, 1);
      return m;
    };

    const fres = new THREE.ShaderMaterial({
      transparent: true,
      blending: AD,
      depthWrite: false,
      uniforms: { c: { value: new THREE.Color(0x2ee6ff) } },
      vertexShader:
        'varying vec3 n;varying vec3 v;void main(){n=normalize(normalMatrix*normal);vec4 p=modelViewMatrix*vec4(position,1.);v=normalize(-p.xyz);gl_Position=projectionMatrix*p;}',
      fragmentShader:
        'uniform vec3 c;varying vec3 n;varying vec3 v;void main(){float f=pow(1.-abs(dot(n,v)),2.5);gl_FragColor=vec4(c*f*1.6,f);}'
    });

    const grid = new THREE.GridHelper(80, 80, 0x0a7c93, 0x0a2740);
    grid.position.y = -4.4;
    grid.material.transparent = true;
    grid.material.opacity = 0.45;
    sc.add(grid);

    const hz = spr(0x00b8d9, 46, 0.35);
    hz.position.set(0, -1, -22);
    sc.add(hz);

    const g = new THREE.Group();
    sc.add(g);

    const core = new THREE.Group();
    g.add(core);
    core.add(new THREE.Mesh(new THREE.SphereGeometry(1.25, 48, 32), fres));
    core.add(
      new THREE.Mesh(
        new THREE.SphereGeometry(0.5, 24, 16),
        new THREE.MeshBasicMaterial({ color: 0xbff7ff })
      )
    );

    const shell = new THREE.Mesh(
      new THREE.IcosahedronGeometry(1.6, 2),
      new THREE.MeshBasicMaterial({
        color: 0x2ee6ff,
        wireframe: true,
        transparent: true,
        opacity: 0.12,
        blending: AD,
        depthWrite: false
      })
    );
    core.add(shell);

    const r1 = new THREE.Mesh(
      new THREE.TorusGeometry(2, 0.012, 8, 160),
      new THREE.MeshBasicMaterial({
        color: 0x2ee6ff,
        transparent: true,
        opacity: 0.6,
        blending: AD
      })
    );
    r1.rotation.x = 1.2;
    core.add(r1);

    const r2 = r1.clone();
    r2.scale.setScalar(1.3);
    r2.rotation.set(0.4, 0, 1);
    core.add(r2);

    const halo = spr(0x2ee6ff, 7, 0.55);
    core.add(halo);

    const P = NODES.map((n, i) => {
      if (n.id === 'prompt_checker') {
        return new THREE.Vector3(0, 0, 0);
      }
      return new THREE.Vector3(
        Math.cos(i * 0.75) * 4.6,
        (i - 4.5) * 0.6,
        Math.sin(i * 0.75) * 4.6
      );
    });

    const N = NODES.map((n, i) => {
      const isChecker = n.id === 'prompt_checker';
      const gr = new THREE.Group();
      gr.position.copy(P[i]);
      g.add(gr);

      const hitRadius = isChecker ? 1.6 : 0.55;
      const hit = new THREE.Mesh(
        new THREE.SphereGeometry(hitRadius, 10, 10),
        new THREE.MeshBasicMaterial({ transparent: true, opacity: 0, depthWrite: false })
      );
      hit.userData.id = n.id;

      if (isChecker) {
        const ring = new THREE.Mesh(
          new THREE.TorusGeometry(1.8, 0.02, 8, 80),
          new THREE.MeshBasicMaterial({
            color: 0x00e5ff,
            transparent: true,
            opacity: 0.85,
            blending: AD
          })
        );
        ring.rotation.x = Math.PI / 2;

        const pulse = new THREE.Mesh(
          new THREE.RingGeometry(1.5, 1.7, 48),
          new THREE.MeshBasicMaterial({
            color: 0xff3b4e,
            transparent: true,
            opacity: 0,
            side: THREE.DoubleSide,
            blending: AD,
            depthWrite: false
          })
        );

        const gw = spr(0x00e5ff, 4.0, 0.6);
        const dot = new THREE.Mesh(
          new THREE.SphereGeometry(0.2, 16, 12),
          new THREE.MeshBasicMaterial({ color: 0xffffff })
        );
        const sh = new THREE.Mesh(
          new THREE.IcosahedronGeometry(1.5, 2),
          new THREE.MeshBasicMaterial({
            color: 0x00e5ff,
            wireframe: true,
            transparent: true,
            opacity: 0.25,
            blending: AD,
            depthWrite: false
          })
        );

        gr.add(dot, sh, ring, pulse, gw, hit);
        return { gr, dot, sh, ring, pulse, gw, hit, c: new THREE.Color(0x00e5ff), isChecker: true };
      }

      const dot = new THREE.Mesh(
        new THREE.SphereGeometry(0.13, 16, 12),
        new THREE.MeshBasicMaterial({ color: 0xffffff })
      );

      const sh = new THREE.Mesh(
        new THREE.IcosahedronGeometry(0.3, 1),
        new THREE.MeshBasicMaterial({
          color: 0x3a4a66,
          wireframe: true,
          transparent: true,
          opacity: 0.7,
          blending: AD,
          depthWrite: false
        })
      );

      const ring = new THREE.Mesh(
        new THREE.TorusGeometry(0.46, 0.01, 8, 64),
        new THREE.MeshBasicMaterial({
          color: 0x3a4a66,
          transparent: true,
          opacity: 0.7,
          blending: AD
        })
      );
      ring.rotation.x = 1.2;

      const pulse = new THREE.Mesh(
        new THREE.RingGeometry(0.3, 0.34, 48),
        new THREE.MeshBasicMaterial({
          color: 0xff3b4e,
          transparent: true,
          opacity: 0,
          side: THREE.DoubleSide,
          blending: AD,
          depthWrite: false
        })
      );

      const gw = spr(0x3a4a66, 1.5, 0.7);

      gr.add(dot, sh, ring, pulse, gw, hit);
      return { gr, dot, sh, ring, pulse, gw, hit, c: new THREE.Color(0x3a4a66), isChecker: false };
    });

    const E = [];
    for (let i = 0; i < NODES.length - 1; i++) {
      const l = new THREE.Line(
        new THREE.BufferGeometry().setFromPoints([P[i], P[i + 1]]),
        new THREE.LineBasicMaterial({
          color: 0x1b2a44,
          transparent: true,
          opacity: 0.7,
          blending: AD
        })
      );
      g.add(l);
      E.push({
        l,
        ps: [0, 1, 2].map(() => {
          const s = spr(0x2ee6ff, 0.5, 0);
          g.add(s);
          return s;
        })
      });
    }

    const curve = new THREE.QuadraticBezierCurve3(P[7], new THREE.Vector3(0, P[6].y, 0), P[5]);
    g.add(
      new THREE.Line(
        new THREE.BufferGeometry().setFromPoints(curve.getPoints(32)),
        new THREE.LineBasicMaterial({
          color: 0x8b5cf6,
          transparent: true,
          opacity: 0.35,
          blending: AD
        })
      )
    );

    const pa = new Float32Array(960);
    for (let i = 0; i < 960; i++) pa[i] = (Math.random() - 0.5) * (i % 3 === 1 ? 12 : 26);
    const pg = new THREE.BufferGeometry();
    pg.setAttribute('position', new THREE.BufferAttribute(pa, 3));
    const pts = new THREE.Points(
      pg,
      new THREE.PointsMaterial({
        map: GT,
        size: 0.22,
        transparent: true,
        opacity: 0.7,
        blending: AD,
        depthWrite: false,
        color: 0x2ee6ff
      })
    );
    sc.add(pts);

    const lbs = NODES.map(n => {
      const d = document.createElement('div');
      d.className = 'lb2';
      d.textContent = n.label;
      el.appendChild(d);
      return d;
    });

    const ray = new THREE.Raycaster();
    const mv = new THREE.Vector2();
    const mouse = { x: 0, y: 0 };
    const cv = gl.domElement;
    let down = null;
    let moved = 0;
    let flash = 0;
    let pf = false;
    let raf;

    cv.onpointerdown = e => {
      down = e.clientX;
      moved = 0;
    };

    cv.onpointermove = e => {
      const r = cv.getBoundingClientRect();
      mouse.x = ((e.clientX - r.left) / r.width) * 2 - 1;
      mouse.y = ((e.clientY - r.top) / r.height) * 2 - 1;
      if (down != null) {
        const dx = e.clientX - down;
        g.rotation.y += dx * 0.008;
        moved += Math.abs(dx);
        down = e.clientX;
      }
    };

    cv.onpointerup = e => {
      down = null;
      if (moved < 4) {
        const r = cv.getBoundingClientRect();
        mv.set(
          ((e.clientX - r.left) / r.width) * 2 - 1,
          -((e.clientY - r.top) / r.height) * 2 + 1
        );
        ray.setFromCamera(mv, cam);
        const h = ray.intersectObjects(N.map(o => o.hit))[0];
        if (st.current.onSelect) {
          st.current.onSelect(h ? h.object.userData.id : null);
        }
      }
    };

    const tick = () => {
      raf = requestAnimationFrame(tick);
      const t = performance.now() / 1000;
      const nd = st.current.nodes;
      const bad = Object.values(nd).some(x => x.status === 'failed');
      if (bad && !pf) flash = 1;
      pf = bad;
      flash *= 0.95;

      if (down == null) g.rotation.y += 0.0012;
      core.rotation.y += 0.004;
      shell.rotation.y -= 0.003;
      r1.rotation.z += 0.01;
      r2.rotation.z -= 0.008;

      fres.uniforms.c.value.lerp(new THREE.Color(bad ? 0xff3b4e : 0x2ee6ff), 0.05);
      halo.material.color.lerp(new THREE.Color(bad ? 0xff3b4e : 0x2ee6ff), 0.05);
      hz.material.color.lerp(new THREE.Color(bad ? 0xb0182a : 0x00b8d9), 0.05);
      hz.material.opacity = 0.3 + flash * 0.4;

      N.forEach((o, i) => {
        const s = nd[NODES[i].id].status;
        o.c.lerp(new THREE.Color(CC[s]), 0.12);
        o.dot.material.color.copy(o.c).lerp(new THREE.Color(0xffffff), 0.55);
        o.sh.material.color.copy(o.c);
        o.ring.material.color.copy(o.c);
        o.gw.material.color.copy(o.c);

        const act = s === 'running' || s === 'wait';
        const k = act ? 1 + Math.sin(t * 5) * 0.1 : 1;
        o.sh.scale.setScalar(k);
        o.sh.rotation.y += 0.02;
        o.ring.rotation.z += 0.015;
        o.gw.scale.setScalar((s === 'pending' ? 1 : 1.9) * k);
        o.gw.material.opacity = s === 'pending' ? 0.25 : 0.8;

        const ph = (t * 0.8) % 1;
        o.pulse.material.opacity = s === 'failed' ? 1 - ph : 0;
        o.pulse.scale.setScalar(1 + ph * 3.5);
        o.pulse.lookAt(cam.position);

        const v = o.gr.getWorldPosition(new THREE.Vector3()).project(cam);
        const yOffset = o.isChecker ? 36 : 22;
        lbs[i].style.transform = `translate(${(v.x * 0.5 + 0.5) * W()}px,${(-v.y * 0.5 + 0.5) * H() + yOffset}px) translateX(-50%)`;
        lbs[i].style.color = COL[s];
        if (o.isChecker) {
          lbs[i].style.fontWeight = '700';
          lbs[i].style.textShadow = '0 0 12px rgba(0,229,255,0.8)';
          lbs[i].style.fontSize = '12px';
        }
        lbs[i].style.display = v.z > 1 ? 'none' : 'block';
      });

      E.forEach((e, i) => {
        const s = nd[NODES[i + 1].id].status;
        const run = s === 'running';
        e.l.material.color.set(s === 'pending' ? 0x1b2a44 : CC[s]);
        e.ps.forEach((p, k) => {
          p.material.opacity = run ? 0.9 : 0;
          if (run) p.position.lerpVectors(P[i], P[i + 1], (t * 0.8 + k / 3) % 1);
        });
      });

      pts.rotation.y += 0.0004;
      cam.position.set(
        Math.sin(t * 0.12) * 2.5 + mouse.x * 1.5 + Math.sin(t * 80) * 0.05 * flash,
        1.4 + Math.sin(t * 0.09) * 0.4 - mouse.y * 0.7,
        12 + Math.cos(t * 0.1)
      );
      cam.lookAt(0, -0.2, 0);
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
    <div
      ref={ref}
      style={{
        position: 'absolute',
        inset: 0,
        touchAction: 'none'
      }}
    />
  );
}

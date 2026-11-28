import * as THREE from 'three';
import { NODES } from '../services/constants';

export const CC = {
  pending: 0x3a4a66,
  running: 0x2ee6ff,
  done: 0x35d6c0,
  failed: 0xff3b4e,
  wait: 0xffb020
};

export function glowTex() {
  const c = document.createElement('canvas');
  c.width = c.height = 128;
  const x = c.getContext('2d'),
    g = x.createRadialGradient(64, 64, 0, 64, 64, 64);
  g.addColorStop(0, 'rgba(255,255,255,1)');
  g.addColorStop(0.25, 'rgba(255,255,255,.35)');
  g.addColorStop(1, 'rgba(255,255,255,0)');
  x.fillStyle = g;
  x.fillRect(0, 0, 128, 128);
  return new THREE.CanvasTexture(c);
}

export function createLabelSprite(text) {
  const c = document.createElement('canvas');
  c.width = 256;
  c.height = 48;
  const x = c.getContext('2d');
  x.font = 'bold 24px Arial, sans-serif';
  x.fillStyle = '#d8e6f2';
  x.textAlign = 'center';
  x.fillText(text, 128, 32);
  const s = new THREE.Sprite(
    new THREE.SpriteMaterial({
      map: new THREE.CanvasTexture(c),
      transparent: true
    })
  );
  s.scale.set(2.2, 0.41, 1);
  return s;
}

export const NP = NODES.map(
  (_, i) =>
    new THREE.Vector3((i - 4.5) * 1.9, Math.sin(i * 0.9) * 0.6, Math.cos(i * 0.9) * 0.8)
);

export const lp = (a, b, k) => a + (b - a) * k;

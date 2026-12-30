// The audio engine of Best Take, on made signals: exact cuts, even loudness, no clicks.
//   node --test tests/js/*.test.mjs
import assert from 'node:assert/strict';
import test from 'node:test';
await import('../../jsa/web/static/besttake.js');
const B = globalThis.BestTake, RATE = 24000;

let seed = 7;
const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647 - 0.5;
// [seconds, loudness]: a wavering tone for talk, 0 for the room. Room noise under all of it.
function make(parts, hiss = 0.002) {
  const out = [];
  for (const [s, a] of parts) {
    const n = Math.round(s * RATE);
    for (let i = 0; i < n; i++) out.push(a * Math.sin(2 * Math.PI * 190 * i / RATE) * (0.75 + 0.25 * Math.sin(2 * Math.PI * 4 * i / RATE)) + hiss * rand() * 2);
  }
  return Float32Array.from(out);
}
const near = (a, b, d, m) => assert.ok(Math.abs(a - b) <= d, `${m || ''} ${a} is not within ${d} of ${b}`);
const rms = (x, a, b) => { let s = 0; for (let i = a; i < b; i++) s += x[i] * x[i]; return B.db(Math.sqrt(s / (b - a))); };

test('speech is found where it is, and a click is not speech', () => {
  const x = make([[1, 0], [2, 0.3], [1.5, 0], [1, 0.3], [1, 0]]); x[Math.round(0.4 * RATE)] = 0.9;
  const s = B.speech(x, RATE);
  assert.equal(s.length, 2);
  near(s[0][0] / RATE, 1, 0.03); near(s[0][1] / RATE, 3, 0.05); near(s[1][0] / RATE, 4.5, 0.03);
});

test('ends are trimmed and only long pauses are shortened', () => {
  const x = make([[1, 0], [1, 0.3], [0.4, 0], [1, 0.3], [2, 0], [1, 0.3], [1.5, 0]]);
  const k = B.keep(x, RATE);
  assert.equal(k.length, 2, 'the short pause is left alone');
  near(k[0][0] / RATE, 0.93, 0.03); near(k[1][1] / RATE, 6.54, 0.05);
  near((k[0][1] - k[0][0] + k[1][1] - k[1][0]) / RATE, 0.07 + 2.4 + B.SHORT + 1 + 0.14, 0.06);
});

test('no speech is ever cut', () => {
  for (const loud of [0.03, 0.1, 0.4]) {
    const x = make([[0.6, 0], [0.8, loud], [0.9, 0], [0.5, loud * 0.5], [1, 0]]);
    const k = B.keep(x, RATE), inside = t => k.some(r => t * RATE >= r[0] && t * RATE < r[1]);
    for (const t of [0.61, 1, 1.39, 2.31, 2.5, 2.79]) assert.ok(inside(t), `${t}s lost at ${loud}`);
  }
});

test('takes at different loudness come out even, and never clip', () => {
  const j = B.join([0.03, 0.12, 0.6].map(a => ({ samples: make([[0.5, 0], [1.5, a], [1, 0]], 0.0008) })), RATE);
  const levels = j.parts.map(p => rms(j.samples, p.start + RATE * 0.3 | 0, p.end - RATE * 0.4 | 0));
  near(Math.max(...levels), Math.min(...levels), 1, 'spread');
  assert.ok(j.samples.every(v => Math.abs(v) <= B.PEAK + 1e-6));
});

test('joins do not click and do not drop to dead silence', () => {
  const t = [[0.5, 0], [1, 0.2], [1.5, 0], [1, 0.2], [1, 0]];
  const j = B.join([{ samples: make(t, 0.004) }, { samples: make(t, 0.008) }], RATE);
  // The steepest step anywhere is no more than the tone's own.
  const own = 2 * Math.PI * 190 / RATE * 0.35; let worst = 0;
  for (let i = 1; i < j.samples.length; i++) worst = Math.max(worst, Math.abs(j.samples[i] - j.samples[i - 1]));
  assert.ok(worst < own + 0.05, `step of ${worst}`);
  const w = RATE * 0.02;
  for (let i = w; i < j.samples.length - 2 * w; i += w) assert.ok(rms(j.samples, i, i + w) > -70, `dead at ${i / RATE}s`);
});

test('the picture’s map says where every kept piece went', () => {
  const a = make([[1, 0], [1, 0.3], [1.5, 0], [1, 0.3], [1, 0]]), b = make([[0.5, 0], [1, 0.3], [0.5, 0]]);
  const j = B.join([{ samples: a }, { samples: b }], RATE);
  assert.equal(j.parts[0].kept.length, 2);
  near((j.parts[1].start - j.parts[0].end) / RATE, B.BETWEEN, 0.001);
  assert.equal(j.parts[1].end, j.samples.length);
  near(j.cut, (a.length + b.length - j.samples.length) / RATE, 1e-9);
});

test('a person’s own trim wins', () => {
  const k = B.keep(make([[0.5, 0], [3, 0.3], [0.5, 0]]), RATE, [RATE, 2 * RATE]);
  assert.deepEqual(k, [[RATE, 2 * RATE]]);
  // And it can bring back what the automatic cut took: a soft ending.
  const w = B.keep(make([[1, 0], [1, 0.3], [2, 0]]), RATE, [0.5 * RATE, 3.5 * RATE]);
  assert.deepEqual([w[0][0], w.at(-1)[1]], [0.5 * RATE, 3.5 * RATE]);
});

test('too quiet or too noisy says so and keeps the whole take', () => {
  for (const x of [make([[2, 0]], 0.0005), make([[2, 0.01]], 0.05), new Float32Array(RATE), new Float32Array(3), new Float32Array(0)]) {
    assert.equal(B.facts(x, RATE), null);
    assert.deepEqual(B.keep(x, RATE), [[0, x.length]]);
    assert.ok(B.join([{ samples: x }, { samples: x }], RATE).samples.every(Number.isFinite));
  }
});

test('the listener waits for a start, allows a breath, and hears the end', () => {
  for (const [room, voice] of [[-70, -25], [-48, -22], [-60, -42]]) {
    const l = new B.Listener(1.6), said = []; const feed = (d, s) => { for (let t = 0; t < s; t += 0.02) said.push(l.hear(d + rand() * 3, 0.02)); return said.at(-1); };
    assert.equal(feed(room, 3), 'waiting', `room ${room}`);
    assert.equal(feed(voice, 2), 'speaking');
    assert.notEqual(feed(room, 1), 'done', 'a breath');
    feed(voice, 1); assert.equal(feed(room, 1.8), 'done', `room ${room}`);
  }
});

test('a hum is not speech, and typing does not keep a take open', () => {
  const run = (l, d, s, spread = 2) => { let r; for (let t = 0; t < s; t += 0.02) r = l.hear(d + rand() * spread, 0.02); return r; };
  for (const hum of [-28, -32, -45]) assert.equal(run(new B.Listener(3.4), hum, 12), 'waiting', `hum ${hum}`);
  const l = new B.Listener(3.4); run(l, -62, 0.5); run(l, -25, 2); let r;
  for (let i = 0; i < 20 && r !== 'done'; i++) { l.hear(-30, 0.02); r = run(l, -62, 0.2); }
  assert.equal(r, 'done', 'clicks every 0.2 s');
});

test('the WAV is a WAV', () => {
  const v = new DataView(B.wav(Float32Array.from([0, 1, -1, 2]), RATE));
  assert.equal(v.byteLength, 52); assert.equal(v.getUint32(24, true), RATE);
  assert.deepEqual([0, 1, 2, 3].map(i => v.getInt16(44 + i * 2, true)), [0, 32767, -32767, 32767]);
});

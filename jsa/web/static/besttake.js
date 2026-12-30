/* Best Take: the audio work, with no page in it so Node can test it
   (tests/js/besttake.test.mjs). Samples are Float32Array, mono, -1 to 1.

   The only edits are these: silence is cut, loudness is evened out and takes
   are joined. No word is moved, made or changed in pitch or speed. */
(function (root) {
  'use strict';

  var FRAME = 0.01;            // seconds in one loudness frame
  var LEAD = 0.07, TAIL = 0.14;   // kept around speech, so no word loses its edge
  var LONG = 0.6, SHORT = 0.32;   // a pause inside a take longer than LONG becomes SHORT
  var BETWEEN = 0.26;          // the breath between two parts
  var FADE = 0.012;            // at every cut
  var TARGET = -20;            // dBFS of speech after evening out
  var MAX_GAIN = 18, PEAK = 0.93;

  function db(x) { return x > 1e-7 ? 20 * Math.log10(x) : -140; }
  function amp(d) { return Math.pow(10, d / 20); }

  function loudness(x, rate) {
    var n = Math.max(1, Math.round(rate * FRAME)), out = new Float32Array(Math.ceil(x.length / n));
    for (var f = 0; f < out.length; f++) {
      var sum = 0, end = Math.min(x.length, (f + 1) * n);
      for (var i = f * n; i < end; i++) { sum += x[i] * x[i]; }
      out[f] = db(Math.sqrt(sum / Math.max(1, end - f * n)));
    }
    return out;
  }

  /* How loud the room is and how loud the voice is, from the take itself: its
     quietest tenth and its loudest. Null when the two are too close to tell. */
  function levels(frames) {
    var s = Array.from(frames).filter(function (d) { return d > -120; }).sort(function (a, b) { return a - b; });
    if (s.length < 8) { return null; }
    var room = Math.max(-75, s[Math.floor(s.length * 0.08)]), voice = s[Math.floor(s.length * 0.92)];
    if (voice < -55 || voice - room < 9) { return null; }
    return { room: room, voice: voice, on: room + Math.max(6, (voice - room) * 0.35), off: room + Math.max(4, (voice - room) * 0.22) };
  }

  /* Where someone is speaking: [[start, end], ...] in samples. Null when the
     recording is too quiet or too noisy to tell. */
  function speech(x, rate) {
    var frames = loudness(x, rate), l = levels(frames), n = Math.max(1, Math.round(rate * FRAME));
    if (!l) { return null; }
    var runs = [], on = -1;
    for (var f = 0; f <= frames.length; f++) {
      var d = f < frames.length ? frames[f] : -140;
      if (on < 0 && d >= l.on) { on = f; } else if (on >= 0 && d < l.off) { runs.push([on, f]); on = -1; }
    }
    var out = [];
    runs.forEach(function (r) {
      var last = out[out.length - 1];
      if (last && r[0] - last[1] < 0.18 / FRAME) { last[1] = r[1]; } else { out.push(r.slice()); }
    });
    out = out.filter(function (r) { return r[1] - r[0] >= 0.09 / FRAME; });   // a click isn't a word
    return out.map(function (r) { return [r[0] * n, Math.min(x.length, r[1] * n)]; });
  }

  /* What of a take is kept: [[start, end], ...] in samples. Ends are trimmed
     to the speech, long pauses inside are cut in their middle. `edges` are a
     person's own trims, in samples, and win. */
  function keep(x, rate, edges, known) {
    var from = edges ? Math.max(0, edges[0]) : 0, to = edges ? Math.min(x.length, edges[1]) : x.length;
    var said = known === undefined ? speech(x, rate) : known;
    if (!said || !said.length) { return [[from, to]]; }
    said = said.map(function (r) { return [Math.max(from, r[0]), Math.min(to, r[1])]; }).filter(function (r) { return r[1] > r[0]; });
    if (!said.length) { return [[from, to]]; }
    var out = [[Math.max(from, said[0][0] - Math.round(LEAD * rate)), said[0][1]]];
    for (var i = 1; i < said.length; i++) {
      var gap = said[i][0] - said[i - 1][1];
      if (gap > LONG * rate) {
        // Most of what is left goes after the word: words fade, they don't end.
        out[out.length - 1][1] = said[i - 1][1] + Math.round(SHORT * 0.6 * rate);
        out.push([said[i][0] - Math.round(SHORT * 0.4 * rate), said[i][1]]);
      } else { out[out.length - 1][1] = said[i][1]; }
    }
    out[out.length - 1][1] = Math.min(to, said[said.length - 1][1] + Math.round(TAIL * rate));
    if (edges) { out[0][0] = from; out[out.length - 1][1] = to; }   // a soft ending the ear hears and the meter doesn't
    return out;
  }

  /* How much louder a take should be, as a factor, from its speech alone. */
  function gain(x, rate, known) {
    var said = known === undefined ? speech(x, rate) : known; if (!said || !said.length) { return 1; }
    var sum = 0, n = 0, peak = 0;
    said.forEach(function (r) { for (var i = r[0]; i < r[1]; i++) { sum += x[i] * x[i]; n++; if (Math.abs(x[i]) > peak) { peak = Math.abs(x[i]); } } });
    var want = Math.min(MAX_GAIN, Math.max(-MAX_GAIN, TARGET - db(Math.sqrt(sum / n))));
    return Math.min(amp(want), PEAK / Math.max(peak, 1e-6));
  }

  /* A stretch of the room with nobody speaking, to lay under the joins: pure
     silence between two parts is what makes a join heard. */
  function room(x, rate) {
    var frames = loudness(x, rate), n = Math.max(1, Math.round(rate * FRAME)), size = Math.round(0.12 / FRAME), best = -1, low = 1e9;
    for (var f = 0; f + size <= frames.length; f++) {
      var top = -200; for (var i = f; i < f + size; i++) { if (frames[i] > top) { top = frames[i]; } }
      if (top < low && top > -120) { low = top; best = f; }
    }
    return best < 0 ? new Float32Array(0) : x.slice(best * n, Math.min(x.length, (best + size) * n));
  }

  /* `length` samples of a room, there and back again so that it has no seam. */
  function stretch(bit, length, g) {
    var out = new Float32Array(length); if (bit.length < 2) { return out; }
    var period = 2 * (bit.length - 1);
    for (var i = 0; i < length; i++) { var p = i % period; out[i] = bit[p < bit.length ? p : period - p] * g; }
    return out;
  }

  /* Add src to out at `at`, fading in and out so that neighbours cross over
     at even power. */
  function lay(out, src, at, fade, first, last) {
    for (var i = 0; i < src.length; i++) {
      var w = 1;
      if (i < fade) { w = first ? i / fade : Math.sin(Math.PI / 2 * i / fade); }
      if (i >= src.length - fade) { w *= last ? (src.length - 1 - i) / fade : Math.cos(Math.PI / 2 * (i - src.length + fade) / fade); }
      if (at + i >= 0 && at + i < out.length) { out[at + i] += src[i] * w; }
    }
  }

  /* Several takes as one answer.
     takes: [{samples, edges}]  ->  {samples, parts: [{start, end, kept, gain}], cut}
     `kept` says where each piece of a take went, for the picture:
     [sourceStart, sourceEnd, placedAt]. `cut` is the seconds taken out. */
  function join(takes, rate) {
    var fade = Math.round(FADE * rate), gap = Math.round(BETWEEN * rate), pieces = [], parts = [], at = 0, before = 0;
    takes.forEach(function (t, k) {
      var g = gain(t.samples, rate), ranges = keep(t.samples, rate, t.edges), part = { start: at, end: at, kept: [], gain: g };
      before += t.samples.length;
      ranges.forEach(function (r, i) {
        var bit = t.samples.slice(r[0], r[1]);
        for (var j = 0; j < bit.length; j++) { bit[j] *= g; }
        if (i) { at -= fade; }                      // pieces of one take overlap by a fade
        pieces.push([bit, at]); part.kept.push([r[0], r[1], at]); at += bit.length;
      });
      part.end = at; parts.push(part);
      if (k < takes.length - 1) {
        // The breath: this take's own room, crossing into the next one's.
        var next = takes[k + 1], hush = stretch(room(t.samples, rate), gap + 2 * fade, g);
        var other = stretch(room(next.samples, rate), gap + 2 * fade, gain(next.samples, rate));
        for (var m = 0; m < hush.length; m++) { var w = m / hush.length; hush[m] = hush[m] * Math.cos(Math.PI / 2 * w) + other[m] * Math.sin(Math.PI / 2 * w); }
        pieces.push([hush, at - fade]); at += gap;
      }
    });
    var out = new Float32Array(at);
    pieces.forEach(function (p, i) { lay(out, p[0], p[1], Math.min(fade, p[0].length >> 1), i === 0, i === pieces.length - 1); });
    var peak = 0; for (var i = 0; i < out.length; i++) { var a = Math.abs(out[i]); if (a > peak) { peak = a; } }
    if (peak > PEAK) { for (i = 0; i < out.length; i++) { out[i] *= PEAK / peak; } }
    return { samples: out, parts: parts, cut: (before - out.length) / rate };
  }

  /* What can be measured about a take, and nothing more: how long the talking
     took and the longest pause in it. Null when it can't be told. */
  function facts(x, rate) {
    var said = speech(x, rate); if (!said) { return null; }
    if (!said.length) { return null; }
    var pause = 0; for (var i = 1; i < said.length; i++) { pause = Math.max(pause, said[i][0] - said[i - 1][1]); }
    return { start: said[0][0] / rate, length: (said[said.length - 1][1] - said[0][0]) / rate, pause: pause / rate };
  }

  /* Listening live: feed it loudness (dB) every so often; it says when the
     person has begun and when they have been quiet long enough. */
  function Listener(quiet) {
    var floor = null, top = -140, begun = false, talked = 0, clock = 0, self = this;
    this.hushed = 0;
    this.hear = function (d, seconds) {
      if (d < -120) { d = -120; }
      // Follows the room down at once and up slowly, so a hum isn't speech.
      floor = floor === null || d < floor ? d : floor + Math.min(d - floor, 1.2 * seconds);
      top = Math.max(top - 3 * seconds, d); clock += seconds;
      // The first moments only say how loud the room is.
      var loud = clock > 0.3 && d > Math.max(floor + 10, -58) && d > top - 26;
      talked = loud ? talked + seconds : 0; self.hushed += seconds;
      // A key, a cough or a door is over before a word is.
      if (talked >= 0.08) { self.hushed = 0; } if (talked >= 0.12) { begun = true; }
      return begun ? (self.hushed >= quiet ? 'done' : loud ? 'speaking' : 'pausing') : 'waiting';
    };
  }

  function wav(x, rate) {
    var b = new ArrayBuffer(44 + x.length * 2), v = new DataView(b);
    function text(at, s) { for (var i = 0; i < s.length; i++) { v.setUint8(at + i, s.charCodeAt(i)); } }
    text(0, 'RIFF'); v.setUint32(4, 36 + x.length * 2, true); text(8, 'WAVEfmt '); v.setUint32(16, 16, true);
    v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, rate, true); v.setUint32(28, rate * 2, true);
    v.setUint16(32, 2, true); v.setUint16(34, 16, true); text(36, 'data'); v.setUint32(40, x.length * 2, true);
    for (var i = 0; i < x.length; i++) { v.setInt16(44 + i * 2, Math.round(Math.max(-1, Math.min(1, x[i])) * 32767), true); }
    return b;
  }

  root.BestTake = { loudness: loudness, levels: levels, speech: speech, keep: keep, gain: gain, room: room, join: join, facts: facts,
    Listener: Listener, wav: wav, db: db, LONG: LONG, SHORT: SHORT, BETWEEN: BETWEEN, PEAK: PEAK, TARGET: TARGET };
})(typeof window === 'undefined' ? globalThis : window);

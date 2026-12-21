// node_modules/ffjavascript/build/browser.esm.js
var hexLen = [0, 1, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 4, 4, 4, 4];
function fromString(s, radix) {
  if (!radix || radix == 10) {
    return BigInt(s);
  } else if (radix == 16) {
    if (s.slice(0, 2) == "0x") {
      return BigInt(s);
    } else {
      return BigInt("0x" + s);
    }
  }
}
var e = fromString;
function fromArray(a, radix) {
  let acc = BigInt(0);
  radix = BigInt(radix);
  for (let i = 0; i < a.length; i++) {
    acc = acc * radix + BigInt(a[i]);
  }
  return acc;
}
function bitLength$6(a) {
  const aS = a.toString(16);
  return (aS.length - 1) * 4 + hexLen[parseInt(aS[0], 16)];
}
function isNegative$4(a) {
  return BigInt(a) < BigInt(0);
}
function isZero$1(a) {
  return !a;
}
function shiftLeft(a, n) {
  return BigInt(a) << BigInt(n);
}
function shiftRight(a, n) {
  return BigInt(a) >> BigInt(n);
}
var shl = shiftLeft;
var shr = shiftRight;
function isOdd$5(a) {
  return (BigInt(a) & BigInt(1)) == BigInt(1);
}
function naf(n) {
  let E = BigInt(n);
  const res = [];
  while (E) {
    if (E & BigInt(1)) {
      const z = 2 - Number(E % BigInt(4));
      res.push(z);
      E = E - BigInt(z);
    } else {
      res.push(0);
    }
    E = E >> BigInt(1);
  }
  return res;
}
function bits(n) {
  let E = BigInt(n);
  const res = [];
  while (E) {
    if (E & BigInt(1)) {
      res.push(1);
    } else {
      res.push(0);
    }
    E = E >> BigInt(1);
  }
  return res;
}
function toNumber$1(s) {
  if (s > BigInt(Number.MAX_SAFE_INTEGER)) {
    throw new Error("Number too big");
  }
  return Number(s);
}
function toArray(s, radix) {
  const res = [];
  let rem = BigInt(s);
  radix = BigInt(radix);
  while (rem) {
    res.unshift(Number(rem % radix));
    rem = rem / radix;
  }
  return res;
}
function add(a, b) {
  return BigInt(a) + BigInt(b);
}
function sub(a, b) {
  return BigInt(a) - BigInt(b);
}
function neg(a) {
  return -BigInt(a);
}
function mul(a, b) {
  return BigInt(a) * BigInt(b);
}
function square$2(a) {
  return BigInt(a) * BigInt(a);
}
function pow(a, b) {
  return BigInt(a) ** BigInt(b);
}
function exp$1(a, b) {
  return BigInt(a) ** BigInt(b);
}
function abs$1(a) {
  return BigInt(a) >= 0 ? BigInt(a) : -BigInt(a);
}
function div(a, b) {
  return BigInt(a) / BigInt(b);
}
function mod(a, b) {
  return BigInt(a) % BigInt(b);
}
function eq(a, b) {
  return BigInt(a) == BigInt(b);
}
function neq(a, b) {
  return BigInt(a) != BigInt(b);
}
function lt(a, b) {
  return BigInt(a) < BigInt(b);
}
function gt(a, b) {
  return BigInt(a) > BigInt(b);
}
function leq(a, b) {
  return BigInt(a) <= BigInt(b);
}
function geq(a, b) {
  return BigInt(a) >= BigInt(b);
}
function band(a, b) {
  return BigInt(a) & BigInt(b);
}
function bor(a, b) {
  return BigInt(a) | BigInt(b);
}
function bxor(a, b) {
  return BigInt(a) ^ BigInt(b);
}
function land(a, b) {
  return BigInt(a) && BigInt(b);
}
function lor(a, b) {
  return BigInt(a) || BigInt(b);
}
function lnot(a) {
  return !BigInt(a);
}
function toRprLE(buff, o, e2, n8) {
  const s = "0000000" + e2.toString(16);
  const v = new Uint32Array(buff.buffer, buff.byteOffset + o, n8 / 4);
  const l = ((s.length - 7) * 4 - 1 >> 5) + 1;
  for (let i = 0; i < l; i++) v[i] = parseInt(s.substring(s.length - 8 * i - 8, s.length - 8 * i), 16);
  for (let i = l; i < v.length; i++) v[i] = 0;
  for (let i = v.length * 4; i < n8; i++) buff[i] = toNumber$1(band(shiftRight(e2, i * 8), 255));
}
function toRprBE(buff, o, e2, n8) {
  const s = "0000000" + e2.toString(16);
  const v = new DataView(buff.buffer, buff.byteOffset + o, n8);
  const l = ((s.length - 7) * 4 - 1 >> 5) + 1;
  for (let i = 0; i < l; i++) v.setUint32(n8 - i * 4 - 4, parseInt(s.substring(s.length - 8 * i - 8, s.length - 8 * i), 16), false);
  for (let i = 0; i < n8 / 4 - l; i++) v[i] = 0;
}
function fromRprLE(buff, o, n8) {
  n8 = n8 || buff.byteLength;
  o = o || 0;
  const v = new Uint32Array(buff.buffer, buff.byteOffset + o, n8 / 4);
  const a = new Array(n8 / 4);
  v.forEach((ch, i) => a[a.length - i - 1] = ch.toString(16).padStart(8, "0"));
  return fromString(a.join(""), 16);
}
function fromRprBE(buff, o, n8) {
  n8 = n8 || buff.byteLength;
  o = o || 0;
  const v = new DataView(buff.buffer, buff.byteOffset + o, n8);
  const a = new Array(n8 / 4);
  for (let i = 0; i < n8 / 4; i++) {
    a[i] = v.getUint32(i * 4, false).toString(16).padStart(8, "0");
  }
  return fromString(a.join(""), 16);
}
function toString(a, radix) {
  return a.toString(radix);
}
function toLEBuff(a) {
  const buff = new Uint8Array(Math.floor((bitLength$6(a) - 1) / 8) + 1);
  toRprLE(buff, 0, a, buff.byteLength);
  return buff;
}
var zero = e(0);
var one = e(1);
var _Scalar = /* @__PURE__ */ Object.freeze({
  __proto__: null,
  abs: abs$1,
  add,
  band,
  bitLength: bitLength$6,
  bits,
  bor,
  bxor,
  div,
  e,
  eq,
  exp: exp$1,
  fromArray,
  fromRprBE,
  fromRprLE,
  fromString,
  geq,
  gt,
  isNegative: isNegative$4,
  isOdd: isOdd$5,
  isZero: isZero$1,
  land,
  leq,
  lnot,
  lor,
  lt,
  mod,
  mul,
  naf,
  neg,
  neq,
  one,
  pow,
  shiftLeft,
  shiftRight,
  shl,
  shr,
  square: square$2,
  sub,
  toArray,
  toLEBuff,
  toNumber: toNumber$1,
  toRprBE,
  toRprLE,
  toString,
  zero
});
var _revTable$1 = [];
for (let i = 0; i < 256; i++) {
  _revTable$1[i] = _revSlow$1(i, 8);
}
function _revSlow$1(idx, bits2) {
  let res = 0;
  let a = idx;
  for (let i = 0; i < bits2; i++) {
    res <<= 1;
    res = res | a & 1;
    a >>= 1;
  }
  return res;
}
function exp(F, base, e2) {
  if (isZero$1(e2)) return F.one;
  const n = bits(e2);
  if (n.length == 0) return F.one;
  let res = base;
  for (let i = n.length - 2; i >= 0; i--) {
    res = F.square(res);
    if (n[i]) {
      res = F.mul(res, base);
    }
  }
  return res;
}
function buildSqrt(F) {
  if (F.m % 2 == 1) {
    if (eq(mod(F.p, 4), 1)) {
      if (eq(mod(F.p, 8), 1)) {
        if (eq(mod(F.p, 16), 1)) {
          alg5_tonelliShanks(F);
        } else if (eq(mod(F.p, 16), 9)) {
          alg4_kong(F);
        } else {
          throw new Error("Field withot sqrt");
        }
      } else if (eq(mod(F.p, 8), 5)) {
        alg3_atkin(F);
      } else {
        throw new Error("Field withot sqrt");
      }
    } else if (eq(mod(F.p, 4), 3)) {
      alg2_shanks(F);
    }
  } else {
    const pm2mod4 = mod(pow(F.p, F.m / 2), 4);
    if (pm2mod4 == 1) {
      alg10_adj(F);
    } else if (pm2mod4 == 3) {
      alg9_adj(F);
    } else {
      alg8_complex(F);
    }
  }
}
function alg5_tonelliShanks(F) {
  F.sqrt_q = pow(F.p, F.m);
  F.sqrt_s = 0;
  F.sqrt_t = sub(F.sqrt_q, 1);
  while (!isOdd$5(F.sqrt_t)) {
    F.sqrt_s = F.sqrt_s + 1;
    F.sqrt_t = div(F.sqrt_t, 2);
  }
  let c0 = F.one;
  while (F.eq(c0, F.one)) {
    const c = F.random();
    F.sqrt_z = F.pow(c, F.sqrt_t);
    c0 = F.pow(F.sqrt_z, 2 ** (F.sqrt_s - 1));
  }
  F.sqrt_tm1d2 = div(sub(F.sqrt_t, 1), 2);
  F.sqrt = function(a) {
    const F2 = this;
    if (F2.isZero(a)) return F2.zero;
    let w = F2.pow(a, F2.sqrt_tm1d2);
    const a0 = F2.pow(F2.mul(F2.square(w), a), 2 ** (F2.sqrt_s - 1));
    if (F2.eq(a0, F2.negone)) return null;
    let v = F2.sqrt_s;
    let x = F2.mul(a, w);
    let b = F2.mul(x, w);
    let z = F2.sqrt_z;
    while (!F2.eq(b, F2.one)) {
      let b2k = F2.square(b);
      let k = 1;
      while (!F2.eq(b2k, F2.one)) {
        b2k = F2.square(b2k);
        k++;
      }
      w = z;
      for (let i = 0; i < v - k - 1; i++) {
        w = F2.square(w);
      }
      z = F2.square(w);
      b = F2.mul(b, z);
      x = F2.mul(x, w);
      v = k;
    }
    return F2.geq(x, F2.zero) ? x : F2.neg(x);
  };
}
function alg4_kong(F) {
  F.sqrt = function() {
    throw new Error("Sqrt alg 4 not implemented");
  };
}
function alg3_atkin(F) {
  F.sqrt = function() {
    throw new Error("Sqrt alg 3 not implemented");
  };
}
function alg2_shanks(F) {
  F.sqrt_q = pow(F.p, F.m);
  F.sqrt_e1 = div(sub(F.sqrt_q, 3), 4);
  F.sqrt = function(a) {
    if (this.isZero(a)) return this.zero;
    const a1 = this.pow(a, this.sqrt_e1);
    const a0 = this.mul(this.square(a1), a);
    if (this.eq(a0, this.negone)) return null;
    const x = this.mul(a1, a);
    return F.geq(x, F.zero) ? x : F.neg(x);
  };
}
function alg10_adj(F) {
  F.sqrt = function() {
    throw new Error("Sqrt alg 10 not implemented");
  };
}
function alg9_adj(F) {
  F.sqrt_q = pow(F.p, F.m / 2);
  F.sqrt_e34 = div(sub(F.sqrt_q, 3), 4);
  F.sqrt_e12 = div(sub(F.sqrt_q, 1), 2);
  F.frobenius = function(n, x) {
    if (n % 2 == 1) {
      return F.conjugate(x);
    } else {
      return x;
    }
  };
  F.sqrt = function(a) {
    const F2 = this;
    const a1 = F2.pow(a, F2.sqrt_e34);
    const alfa = F2.mul(F2.square(a1), a);
    const a0 = F2.mul(F2.frobenius(1, alfa), alfa);
    if (F2.eq(a0, F2.negone)) return null;
    const x0 = F2.mul(a1, a);
    let x;
    if (F2.eq(alfa, F2.negone)) {
      x = F2.mul(x0, [F2.F.zero, F2.F.one]);
    } else {
      const b = F2.pow(F2.add(F2.one, alfa), F2.sqrt_e12);
      x = F2.mul(b, x0);
    }
    return F2.geq(x, F2.zero) ? x : F2.neg(x);
  };
}
function alg8_complex(F) {
  F.sqrt = function() {
    throw new Error("Sqrt alg 8 not implemented");
  };
}
function quarterRound(st, a, b, c, d) {
  st[a] = st[a] + st[b] >>> 0;
  st[d] = (st[d] ^ st[a]) >>> 0;
  st[d] = (st[d] << 16 | st[d] >>> 16 & 65535) >>> 0;
  st[c] = st[c] + st[d] >>> 0;
  st[b] = (st[b] ^ st[c]) >>> 0;
  st[b] = (st[b] << 12 | st[b] >>> 20 & 4095) >>> 0;
  st[a] = st[a] + st[b] >>> 0;
  st[d] = (st[d] ^ st[a]) >>> 0;
  st[d] = (st[d] << 8 | st[d] >>> 24 & 255) >>> 0;
  st[c] = st[c] + st[d] >>> 0;
  st[b] = (st[b] ^ st[c]) >>> 0;
  st[b] = (st[b] << 7 | st[b] >>> 25 & 127) >>> 0;
}
function doubleRound(st) {
  quarterRound(st, 0, 4, 8, 12);
  quarterRound(st, 1, 5, 9, 13);
  quarterRound(st, 2, 6, 10, 14);
  quarterRound(st, 3, 7, 11, 15);
  quarterRound(st, 0, 5, 10, 15);
  quarterRound(st, 1, 6, 11, 12);
  quarterRound(st, 2, 7, 8, 13);
  quarterRound(st, 3, 4, 9, 14);
}
var ChaCha = class {
  constructor(seed) {
    seed = seed || [0, 0, 0, 0, 0, 0, 0, 0];
    this.state = [
      1634760805,
      857760878,
      2036477234,
      1797285236,
      seed[0],
      seed[1],
      seed[2],
      seed[3],
      seed[4],
      seed[5],
      seed[6],
      seed[7],
      0,
      0,
      0,
      0
    ];
    this.idx = 16;
    this.buff = new Array(16);
  }
  nextU32() {
    if (this.idx == 16) this.update();
    return this.buff[this.idx++];
  }
  nextU64() {
    return add(mul(this.nextU32(), 4294967296), this.nextU32());
  }
  nextBool() {
    return (this.nextU32() & 1) == 1;
  }
  update() {
    for (let i = 0; i < 16; i++) this.buff[i] = this.state[i];
    for (let i = 0; i < 10; i++) doubleRound(this.buff);
    for (let i = 0; i < 16; i++) this.buff[i] = this.buff[i] + this.state[i] >>> 0;
    this.idx = 0;
    this.state[12] = this.state[12] + 1 >>> 0;
    if (this.state[12] != 0) return;
    this.state[13] = this.state[13] + 1 >>> 0;
    if (this.state[13] != 0) return;
    this.state[14] = this.state[14] + 1 >>> 0;
    if (this.state[14] != 0) return;
    this.state[15] = this.state[15] + 1 >>> 0;
  }
};
function getRandomBytes(n) {
  let array = new Uint8Array(n);
  {
    if (typeof globalThis.crypto !== "undefined") {
      globalThis.crypto.getRandomValues(array);
    } else {
      for (let i = 0; i < n; i++) {
        array[i] = Math.random() * 4294967296 >>> 0;
      }
    }
  }
  return array;
}
function getRandomSeed() {
  const arr = getRandomBytes(32);
  const arrV = new Uint32Array(arr.buffer);
  const seed = [];
  for (let i = 0; i < 8; i++) {
    seed.push(arrV[i]);
  }
  return seed;
}
var threadRng = null;
function getThreadRng() {
  if (threadRng) return threadRng;
  threadRng = new ChaCha(getRandomSeed());
  return threadRng;
}
var FFT = class {
  constructor(G, F, opMulGF) {
    this.F = F;
    this.G = G;
    this.opMulGF = opMulGF;
    let rem = F.sqrt_t || F.t;
    let s = F.sqrt_s || F.s;
    let nqr = F.one;
    while (F.eq(F.pow(nqr, F.half), F.one)) nqr = F.add(nqr, F.one);
    this.w = new Array(s + 1);
    this.wi = new Array(s + 1);
    this.w[s] = this.F.pow(nqr, rem);
    this.wi[s] = this.F.inv(this.w[s]);
    let n = s - 1;
    while (n >= 0) {
      this.w[n] = this.F.square(this.w[n + 1]);
      this.wi[n] = this.F.square(this.wi[n + 1]);
      n--;
    }
    this.roots = [];
    this._setRoots(Math.min(s, 15));
  }
  _setRoots(n) {
    for (let i = n; i >= 0 && !this.roots[i]; i--) {
      let r = this.F.one;
      const nroots = 1 << i;
      const rootsi = new Array(nroots);
      for (let j = 0; j < nroots; j++) {
        rootsi[j] = r;
        r = this.F.mul(r, this.w[i]);
      }
      this.roots[i] = rootsi;
    }
  }
  fft(p) {
    if (p.length <= 1) return p;
    const bits2 = log2$1(p.length - 1) + 1;
    this._setRoots(bits2);
    const m = 1 << bits2;
    if (p.length != m) {
      throw new Error("Size must be multiple of 2");
    }
    const res = __fft(this, p, bits2, 0, 1);
    return res;
  }
  ifft(p) {
    if (p.length <= 1) return p;
    const bits2 = log2$1(p.length - 1) + 1;
    this._setRoots(bits2);
    const m = 1 << bits2;
    if (p.length != m) {
      throw new Error("Size must be multiple of 2");
    }
    const res = __fft(this, p, bits2, 0, 1);
    const twoinvm = this.F.inv(this.F.mulScalar(this.F.one, m));
    const resn = new Array(m);
    for (let i = 0; i < m; i++) {
      resn[i] = this.opMulGF(res[(m - i) % m], twoinvm);
    }
    return resn;
  }
};
function log2$1(V) {
  return ((V & 4294901760) !== 0 ? (V &= 4294901760, 16) : 0) | ((V & 4278255360) !== 0 ? (V &= 4278255360, 8) : 0) | ((V & 4042322160) !== 0 ? (V &= 4042322160, 4) : 0) | ((V & 3435973836) !== 0 ? (V &= 3435973836, 2) : 0) | (V & 2863311530) !== 0;
}
function __fft(PF, pall, bits2, offset, step) {
  const n = 1 << bits2;
  if (n == 1) {
    return [pall[offset]];
  } else if (n == 2) {
    return [
      PF.G.add(pall[offset], pall[offset + step]),
      PF.G.sub(pall[offset], pall[offset + step])
    ];
  }
  const ndiv2 = n >> 1;
  const p1 = __fft(PF, pall, bits2 - 1, offset, step * 2);
  const p2 = __fft(PF, pall, bits2 - 1, offset + step, step * 2);
  const out = new Array(n);
  for (let i = 0; i < ndiv2; i++) {
    out[i] = PF.G.add(p1[i], PF.opMulGF(p2[i], PF.roots[bits2][i]));
    out[i + ndiv2] = PF.G.sub(p1[i], PF.opMulGF(p2[i], PF.roots[bits2][i]));
  }
  return out;
}
var ZqField = class {
  constructor(p) {
    this.type = "F1";
    this.one = BigInt(1);
    this.zero = BigInt(0);
    this.p = BigInt(p);
    this.m = 1;
    this.negone = this.p - this.one;
    this.two = BigInt(2);
    this.half = this.p >> this.one;
    this.bitLength = bitLength$6(this.p);
    this.mask = (this.one << BigInt(this.bitLength)) - this.one;
    this.n64 = Math.floor((this.bitLength - 1) / 64) + 1;
    this.n32 = this.n64 * 2;
    this.n8 = this.n64 * 8;
    this.R = this.e(this.one << BigInt(this.n64 * 64));
    this.Ri = this.inv(this.R);
    const e2 = this.negone >> this.one;
    this.nqr = this.two;
    let r = this.pow(this.nqr, e2);
    while (!this.eq(r, this.negone)) {
      this.nqr = this.nqr + this.one;
      r = this.pow(this.nqr, e2);
    }
    this.s = 0;
    this.t = this.negone;
    while ((this.t & this.one) == this.zero) {
      this.s = this.s + 1;
      this.t = this.t >> this.one;
    }
    this.nqr_to_t = this.pow(this.nqr, this.t);
    buildSqrt(this);
    this.FFT = new FFT(this, this, this.mul.bind(this));
    this.fft = this.FFT.fft.bind(this.FFT);
    this.ifft = this.FFT.ifft.bind(this.FFT);
    this.w = this.FFT.w;
    this.wi = this.FFT.wi;
    this.shift = this.square(this.nqr);
    this.k = this.exp(this.nqr, 2 ** this.s);
  }
  e(a, b) {
    let res;
    if (!b) {
      res = BigInt(a);
    } else if (b == 16) {
      res = BigInt("0x" + a);
    }
    if (res < 0) {
      let nres = -res;
      if (nres >= this.p) nres = nres % this.p;
      return this.p - nres;
    } else {
      return res >= this.p ? res % this.p : res;
    }
  }
  add(a, b) {
    const res = a + b;
    return res >= this.p ? res - this.p : res;
  }
  sub(a, b) {
    return a >= b ? a - b : this.p - b + a;
  }
  neg(a) {
    return a ? this.p - a : a;
  }
  mul(a, b) {
    return a * b % this.p;
  }
  mulScalar(base, s) {
    return base * this.e(s) % this.p;
  }
  square(a) {
    return a * a % this.p;
  }
  eq(a, b) {
    return a == b;
  }
  neq(a, b) {
    return a != b;
  }
  lt(a, b) {
    const aa = a > this.half ? a - this.p : a;
    const bb = b > this.half ? b - this.p : b;
    return aa < bb;
  }
  gt(a, b) {
    const aa = a > this.half ? a - this.p : a;
    const bb = b > this.half ? b - this.p : b;
    return aa > bb;
  }
  leq(a, b) {
    const aa = a > this.half ? a - this.p : a;
    const bb = b > this.half ? b - this.p : b;
    return aa <= bb;
  }
  geq(a, b) {
    const aa = a > this.half ? a - this.p : a;
    const bb = b > this.half ? b - this.p : b;
    return aa >= bb;
  }
  div(a, b) {
    return this.mul(a, this.inv(b));
  }
  idiv(a, b) {
    if (!b) throw new Error("Division by zero");
    return a / b;
  }
  inv(a) {
    if (!a) throw new Error("Division by zero");
    let t = this.zero;
    let r = this.p;
    let newt = this.one;
    let newr = a % this.p;
    while (newr) {
      let q = r / newr;
      [t, newt] = [newt, t - q * newt];
      [r, newr] = [newr, r - q * newr];
    }
    if (t < this.zero) t += this.p;
    return t;
  }
  mod(a, b) {
    return a % b;
  }
  pow(b, e2) {
    return exp(this, b, e2);
  }
  exp(b, e2) {
    return exp(this, b, e2);
  }
  band(a, b) {
    const res = a & b & this.mask;
    return res >= this.p ? res - this.p : res;
  }
  bor(a, b) {
    const res = (a | b) & this.mask;
    return res >= this.p ? res - this.p : res;
  }
  bxor(a, b) {
    const res = (a ^ b) & this.mask;
    return res >= this.p ? res - this.p : res;
  }
  bnot(a) {
    const res = a ^ this.mask;
    return res >= this.p ? res - this.p : res;
  }
  shl(a, b) {
    if (Number(b) < this.bitLength) {
      const res = a << b & this.mask;
      return res >= this.p ? res - this.p : res;
    } else {
      const nb = this.p - b;
      if (Number(nb) < this.bitLength) {
        return a >> nb;
      } else {
        return this.zero;
      }
    }
  }
  shr(a, b) {
    if (Number(b) < this.bitLength) {
      return a >> b;
    } else {
      const nb = this.p - b;
      if (Number(nb) < this.bitLength) {
        const res = a << nb & this.mask;
        return res >= this.p ? res - this.p : res;
      } else {
        return 0;
      }
    }
  }
  land(a, b) {
    return a && b ? this.one : this.zero;
  }
  lor(a, b) {
    return a || b ? this.one : this.zero;
  }
  lnot(a) {
    return a ? this.zero : this.one;
  }
  sqrt_old(n) {
    if (n == this.zero) return this.zero;
    const res = this.pow(n, this.negone >> this.one);
    if (res != this.one) return null;
    let m = this.s;
    let c = this.nqr_to_t;
    let t = this.pow(n, this.t);
    let r = this.pow(n, this.add(this.t, this.one) >> this.one);
    while (t != this.one) {
      let sq = this.square(t);
      let i = 1;
      while (sq != this.one) {
        i++;
        sq = this.square(sq);
      }
      let b = c;
      for (let j = 0; j < m - i - 1; j++) b = this.square(b);
      m = i;
      c = this.square(b);
      t = this.mul(t, c);
      r = this.mul(r, b);
    }
    if (r > this.p >> this.one) {
      r = this.neg(r);
    }
    return r;
  }
  normalize(a, b) {
    a = BigInt(a, b);
    if (a < 0) {
      let na = -a;
      if (na >= this.p) na = na % this.p;
      return this.p - na;
    } else {
      return a >= this.p ? a % this.p : a;
    }
  }
  random() {
    const nBytes = this.bitLength * 2 / 8;
    let res = this.zero;
    for (let i = 0; i < nBytes; i++) {
      res = (res << BigInt(8)) + BigInt(getRandomBytes(1)[0]);
    }
    return res % this.p;
  }
  toString(a, base) {
    base = base || 10;
    let vs;
    if (a > this.half && base == 10) {
      const v = this.p - a;
      vs = "-" + v.toString(base);
    } else {
      vs = a.toString(base);
    }
    return vs;
  }
  isZero(a) {
    return a == this.zero;
  }
  fromRng(rng) {
    let v;
    do {
      v = this.zero;
      for (let i = 0; i < this.n64; i++) {
        v += rng.nextU64() << BigInt(64 * i);
      }
      v &= this.mask;
    } while (v >= this.p);
    v = v * this.Ri % this.p;
    return v;
  }
  fft(a) {
    return this.FFT.fft(a);
  }
  ifft(a) {
    return this.FFT.ifft(a);
  }
  // Returns a buffer with Little Endian Representation
  toRprLE(buff, o, e2) {
    toRprLE(buff, o, e2, this.n64 * 8);
  }
  // Returns a buffer with Big Endian Representation
  toRprBE(buff, o, e2) {
    toRprBE(buff, o, e2, this.n64 * 8);
  }
  // Returns a buffer with Big Endian Montgomery Representation
  toRprBEM(buff, o, e2) {
    return this.toRprBE(buff, o, this.mul(this.R, e2));
  }
  toRprLEM(buff, o, e2) {
    return this.toRprLE(buff, o, this.mul(this.R, e2));
  }
  // Pases a buffer with Little Endian Representation
  fromRprLE(buff, o) {
    return fromRprLE(buff, o, this.n8);
  }
  // Pases a buffer with Big Endian Representation
  fromRprBE(buff, o) {
    return fromRprBE(buff, o, this.n8);
  }
  fromRprLEM(buff, o) {
    return this.mul(this.fromRprLE(buff, o), this.Ri);
  }
  fromRprBEM(buff, o) {
    return this.mul(this.fromRprBE(buff, o), this.Ri);
  }
  toObject(a) {
    return a;
  }
};
var utils$6 = {};
utils$6.bigInt2BytesLE = function bigInt2BytesLE(_a, len) {
  const b = Array(len);
  let v = BigInt(_a);
  for (let i = 0; i < len; i++) {
    b[i] = Number(v & 0xFFn);
    v = v >> 8n;
  }
  return b;
};
utils$6.bigInt2U32LE = function bigInt2BytesLE2(_a, len) {
  const b = Array(len);
  let v = BigInt(_a);
  for (let i = 0; i < len; i++) {
    b[i] = Number(v & 0xFFFFFFFFn);
    v = v >> 32n;
  }
  return b;
};
utils$6.isOcamNum = function(a) {
  if (!Array.isArray(a)) return false;
  if (a.length != 3) return false;
  if (typeof a[0] !== "number") return false;
  if (typeof a[1] !== "number") return false;
  if (!Array.isArray(a[2])) return false;
  return true;
};
var build_int = function buildInt(module, n64, _prefix) {
  const prefix = _prefix || "int";
  if (module.modules[prefix]) return prefix;
  module.modules[prefix] = {};
  const n32 = n64 * 2;
  const n8 = n64 * 8;
  function buildCopy() {
    const f = module.addFunction(prefix + "_copy");
    f.addParam("px", "i32");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    for (let i = 0; i < n64; i++) {
      f.addCode(
        c.i64_store(
          c.getLocal("pr"),
          i * 8,
          c.i64_load(
            c.getLocal("px"),
            i * 8
          )
        )
      );
    }
  }
  function buildZero() {
    const f = module.addFunction(prefix + "_zero");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    for (let i = 0; i < n64; i++) {
      f.addCode(
        c.i64_store(
          c.getLocal("pr"),
          i * 8,
          c.i64_const(0)
        )
      );
    }
  }
  function buildOne() {
    const f = module.addFunction(prefix + "_one");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    f.addCode(
      c.i64_store(
        c.getLocal("pr"),
        0,
        c.i64_const(1)
      )
    );
    for (let i = 1; i < n64; i++) {
      f.addCode(
        c.i64_store(
          c.getLocal("pr"),
          i * 8,
          c.i64_const(0)
        )
      );
    }
  }
  function buildIsZero() {
    const f = module.addFunction(prefix + "_isZero");
    f.addParam("px", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    function getCompCode(n) {
      if (n == 0) {
        return c.ret(c.i64_eqz(
          c.i64_load(c.getLocal("px"))
        ));
      }
      return c.if(
        c.i64_eqz(
          c.i64_load(c.getLocal("px"), n * 8)
        ),
        getCompCode(n - 1),
        c.ret(c.i32_const(0))
      );
    }
    f.addCode(getCompCode(n64 - 1));
    f.addCode(c.ret(c.i32_const(0)));
  }
  function buildEq() {
    const f = module.addFunction(prefix + "_eq");
    f.addParam("px", "i32");
    f.addParam("py", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    function getCompCode(n) {
      if (n == 0) {
        return c.ret(c.i64_eq(
          c.i64_load(c.getLocal("px")),
          c.i64_load(c.getLocal("py"))
        ));
      }
      return c.if(
        c.i64_eq(
          c.i64_load(c.getLocal("px"), n * 8),
          c.i64_load(c.getLocal("py"), n * 8)
        ),
        getCompCode(n - 1),
        c.ret(c.i32_const(0))
      );
    }
    f.addCode(getCompCode(n64 - 1));
    f.addCode(c.ret(c.i32_const(0)));
  }
  function buildGte() {
    const f = module.addFunction(prefix + "_gte");
    f.addParam("px", "i32");
    f.addParam("py", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    function getCompCode(n) {
      if (n == 0) {
        return c.ret(c.i64_ge_u(
          c.i64_load(c.getLocal("px")),
          c.i64_load(c.getLocal("py"))
        ));
      }
      return c.if(
        c.i64_lt_u(
          c.i64_load(c.getLocal("px"), n * 8),
          c.i64_load(c.getLocal("py"), n * 8)
        ),
        c.ret(c.i32_const(0)),
        c.if(
          c.i64_gt_u(
            c.i64_load(c.getLocal("px"), n * 8),
            c.i64_load(c.getLocal("py"), n * 8)
          ),
          c.ret(c.i32_const(1)),
          getCompCode(n - 1)
        )
      );
    }
    f.addCode(getCompCode(n64 - 1));
    f.addCode(c.ret(c.i32_const(0)));
  }
  function buildAdd() {
    const f = module.addFunction(prefix + "_add");
    f.addParam("x", "i32");
    f.addParam("y", "i32");
    f.addParam("r", "i32");
    f.setReturnType("i32");
    f.addLocal("c", "i64");
    const c = f.getCodeBuilder();
    f.addCode(c.setLocal(
      "c",
      c.i64_add(
        c.i64_load32_u(c.getLocal("x")),
        c.i64_load32_u(c.getLocal("y"))
      )
    ));
    f.addCode(c.i64_store32(
      c.getLocal("r"),
      c.getLocal("c")
    ));
    for (let i = 1; i < n32; i++) {
      f.addCode(c.setLocal(
        "c",
        c.i64_add(
          c.i64_add(
            c.i64_load32_u(c.getLocal("x"), 4 * i),
            c.i64_load32_u(c.getLocal("y"), 4 * i)
          ),
          c.i64_shr_u(c.getLocal("c"), c.i64_const(32))
        )
      ));
      f.addCode(c.i64_store32(
        c.getLocal("r"),
        i * 4,
        c.getLocal("c")
      ));
    }
    f.addCode(c.i32_wrap_i64(c.i64_shr_u(c.getLocal("c"), c.i64_const(32))));
  }
  function buildSub() {
    const f = module.addFunction(prefix + "_sub");
    f.addParam("x", "i32");
    f.addParam("y", "i32");
    f.addParam("r", "i32");
    f.setReturnType("i32");
    f.addLocal("c", "i64");
    const c = f.getCodeBuilder();
    f.addCode(c.setLocal(
      "c",
      c.i64_sub(
        c.i64_load32_u(c.getLocal("x")),
        c.i64_load32_u(c.getLocal("y"))
      )
    ));
    f.addCode(c.i64_store32(
      c.getLocal("r"),
      c.i64_and(
        c.getLocal("c"),
        c.i64_const("0xFFFFFFFF")
      )
    ));
    for (let i = 1; i < n32; i++) {
      f.addCode(c.setLocal(
        "c",
        c.i64_add(
          c.i64_sub(
            c.i64_load32_u(c.getLocal("x"), 4 * i),
            c.i64_load32_u(c.getLocal("y"), 4 * i)
          ),
          c.i64_shr_s(c.getLocal("c"), c.i64_const(32))
        )
      ));
      f.addCode(c.i64_store32(
        c.getLocal("r"),
        i * 4,
        c.i64_and(c.getLocal("c"), c.i64_const("0xFFFFFFFF"))
      ));
    }
    f.addCode(c.i32_wrap_i64(c.i64_shr_s(c.getLocal("c"), c.i64_const(32))));
  }
  function buildMul() {
    const f = module.addFunction(prefix + "_mul");
    f.addParam("x", "i32");
    f.addParam("y", "i32");
    f.addParam("r", "i32");
    f.addLocal("c0", "i64");
    f.addLocal("c1", "i64");
    for (let i = 0; i < n32; i++) {
      f.addLocal("x" + i, "i64");
      f.addLocal("y" + i, "i64");
    }
    const c = f.getCodeBuilder();
    const loadX = [];
    const loadY = [];
    function mulij(i, j) {
      let X, Y;
      if (!loadX[i]) {
        X = c.teeLocal("x" + i, c.i64_load32_u(c.getLocal("x"), i * 4));
        loadX[i] = true;
      } else {
        X = c.getLocal("x" + i);
      }
      if (!loadY[j]) {
        Y = c.teeLocal("y" + j, c.i64_load32_u(c.getLocal("y"), j * 4));
        loadY[j] = true;
      } else {
        Y = c.getLocal("y" + j);
      }
      return c.i64_mul(X, Y);
    }
    let c0 = "c0";
    let c1 = "c1";
    for (let k = 0; k < n32 * 2 - 1; k++) {
      for (let i = Math.max(0, k - n32 + 1); i <= k && i < n32; i++) {
        const j = k - i;
        f.addCode(
          c.setLocal(
            c0,
            c.i64_add(
              c.i64_and(
                c.getLocal(c0),
                c.i64_const(4294967295)
              ),
              mulij(i, j)
            )
          )
        );
        f.addCode(
          c.setLocal(
            c1,
            c.i64_add(
              c.getLocal(c1),
              c.i64_shr_u(
                c.getLocal(c0),
                c.i64_const(32)
              )
            )
          )
        );
      }
      f.addCode(
        c.i64_store32(
          c.getLocal("r"),
          k * 4,
          c.getLocal(c0)
        )
      );
      [c0, c1] = [c1, c0];
      f.addCode(
        c.setLocal(
          c1,
          c.i64_shr_u(
            c.getLocal(c0),
            c.i64_const(32)
          )
        )
      );
    }
    f.addCode(
      c.i64_store32(
        c.getLocal("r"),
        n32 * 4 * 2 - 4,
        c.getLocal(c0)
      )
    );
  }
  function buildSquare() {
    const f = module.addFunction(prefix + "_square");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    f.addLocal("c0", "i64");
    f.addLocal("c1", "i64");
    f.addLocal("c0_old", "i64");
    f.addLocal("c1_old", "i64");
    for (let i = 0; i < n32; i++) {
      f.addLocal("x" + i, "i64");
    }
    const c = f.getCodeBuilder();
    const loadX = [];
    function mulij(i, j) {
      let X, Y;
      if (!loadX[i]) {
        X = c.teeLocal("x" + i, c.i64_load32_u(c.getLocal("x"), i * 4));
        loadX[i] = true;
      } else {
        X = c.getLocal("x" + i);
      }
      if (!loadX[j]) {
        Y = c.teeLocal("x" + j, c.i64_load32_u(c.getLocal("x"), j * 4));
        loadX[j] = true;
      } else {
        Y = c.getLocal("x" + j);
      }
      return c.i64_mul(X, Y);
    }
    let c0 = "c0";
    let c1 = "c1";
    let c0_old = "c0_old";
    let c1_old = "c1_old";
    for (let k = 0; k < n32 * 2 - 1; k++) {
      f.addCode(
        c.setLocal(c0, c.i64_const(0)),
        c.setLocal(c1, c.i64_const(0))
      );
      for (let i = Math.max(0, k - n32 + 1); i < k + 1 >> 1 && i < n32; i++) {
        const j = k - i;
        f.addCode(
          c.setLocal(
            c0,
            c.i64_add(
              c.i64_and(
                c.getLocal(c0),
                c.i64_const(4294967295)
              ),
              mulij(i, j)
            )
          )
        );
        f.addCode(
          c.setLocal(
            c1,
            c.i64_add(
              c.getLocal(c1),
              c.i64_shr_u(
                c.getLocal(c0),
                c.i64_const(32)
              )
            )
          )
        );
      }
      f.addCode(
        c.setLocal(
          c0,
          c.i64_shl(
            c.i64_and(
              c.getLocal(c0),
              c.i64_const(4294967295)
            ),
            c.i64_const(1)
          )
        )
      );
      f.addCode(
        c.setLocal(
          c1,
          c.i64_add(
            c.i64_shl(
              c.getLocal(c1),
              c.i64_const(1)
            ),
            c.i64_shr_u(
              c.getLocal(c0),
              c.i64_const(32)
            )
          )
        )
      );
      if (k % 2 == 0) {
        f.addCode(
          c.setLocal(
            c0,
            c.i64_add(
              c.i64_and(
                c.getLocal(c0),
                c.i64_const(4294967295)
              ),
              mulij(k >> 1, k >> 1)
            )
          )
        );
        f.addCode(
          c.setLocal(
            c1,
            c.i64_add(
              c.getLocal(c1),
              c.i64_shr_u(
                c.getLocal(c0),
                c.i64_const(32)
              )
            )
          )
        );
      }
      if (k > 0) {
        f.addCode(
          c.setLocal(
            c0,
            c.i64_add(
              c.i64_and(
                c.getLocal(c0),
                c.i64_const(4294967295)
              ),
              c.i64_and(
                c.getLocal(c0_old),
                c.i64_const(4294967295)
              )
            )
          )
        );
        f.addCode(
          c.setLocal(
            c1,
            c.i64_add(
              c.i64_add(
                c.getLocal(c1),
                c.i64_shr_u(
                  c.getLocal(c0),
                  c.i64_const(32)
                )
              ),
              c.getLocal(c1_old)
            )
          )
        );
      }
      f.addCode(
        c.i64_store32(
          c.getLocal("r"),
          k * 4,
          c.getLocal(c0)
        )
      );
      f.addCode(
        c.setLocal(
          c0_old,
          c.getLocal(c1)
        ),
        c.setLocal(
          c1_old,
          c.i64_shr_u(
            c.getLocal(c0_old),
            c.i64_const(32)
          )
        )
      );
    }
    f.addCode(
      c.i64_store32(
        c.getLocal("r"),
        n32 * 4 * 2 - 4,
        c.getLocal(c0_old)
      )
    );
  }
  function buildSquareOld() {
    const f = module.addFunction(prefix + "_squareOld");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    f.addCode(c.call(prefix + "_mul", c.getLocal("x"), c.getLocal("x"), c.getLocal("r")));
  }
  function _buildMul1() {
    const f = module.addFunction(prefix + "__mul1");
    f.addParam("px", "i32");
    f.addParam("y", "i64");
    f.addParam("pr", "i32");
    f.addLocal("c", "i64");
    const c = f.getCodeBuilder();
    f.addCode(c.setLocal(
      "c",
      c.i64_mul(
        c.i64_load32_u(c.getLocal("px"), 0, 0),
        c.getLocal("y")
      )
    ));
    f.addCode(c.i64_store32(
      c.getLocal("pr"),
      0,
      0,
      c.getLocal("c")
    ));
    for (let i = 1; i < n32; i++) {
      f.addCode(c.setLocal(
        "c",
        c.i64_add(
          c.i64_mul(
            c.i64_load32_u(c.getLocal("px"), 4 * i, 0),
            c.getLocal("y")
          ),
          c.i64_shr_u(c.getLocal("c"), c.i64_const(32))
        )
      ));
      f.addCode(c.i64_store32(
        c.getLocal("pr"),
        i * 4,
        0,
        c.getLocal("c")
      ));
    }
  }
  function _buildAdd1() {
    const f = module.addFunction(prefix + "__add1");
    f.addParam("x", "i32");
    f.addParam("y", "i64");
    f.addLocal("c", "i64");
    f.addLocal("px", "i32");
    const c = f.getCodeBuilder();
    f.addCode(c.setLocal("px", c.getLocal("x")));
    f.addCode(c.setLocal(
      "c",
      c.i64_add(
        c.i64_load32_u(c.getLocal("px"), 0, 0),
        c.getLocal("y")
      )
    ));
    f.addCode(c.i64_store32(
      c.getLocal("px"),
      0,
      0,
      c.getLocal("c")
    ));
    f.addCode(c.setLocal(
      "c",
      c.i64_shr_u(
        c.getLocal("c"),
        c.i64_const(32)
      )
    ));
    f.addCode(c.block(c.loop(
      c.br_if(
        1,
        c.i64_eqz(c.getLocal("c"))
      ),
      c.setLocal(
        "px",
        c.i32_add(
          c.getLocal("px"),
          c.i32_const(4)
        )
      ),
      c.setLocal(
        "c",
        c.i64_add(
          c.i64_load32_u(c.getLocal("px"), 0, 0),
          c.getLocal("c")
        )
      ),
      c.i64_store32(
        c.getLocal("px"),
        0,
        0,
        c.getLocal("c")
      ),
      c.setLocal(
        "c",
        c.i64_shr_u(
          c.getLocal("c"),
          c.i64_const(32)
        )
      ),
      c.br(0)
    )));
  }
  function buildDiv() {
    _buildMul1();
    _buildAdd1();
    const f = module.addFunction(prefix + "_div");
    f.addParam("x", "i32");
    f.addParam("y", "i32");
    f.addParam("c", "i32");
    f.addParam("r", "i32");
    f.addLocal("rr", "i32");
    f.addLocal("cc", "i32");
    f.addLocal("eX", "i32");
    f.addLocal("eY", "i32");
    f.addLocal("sy", "i64");
    f.addLocal("sx", "i64");
    f.addLocal("ec", "i32");
    const c = f.getCodeBuilder();
    const Y = c.i32_const(module.alloc(n8));
    const Caux = c.i32_const(module.alloc(n8));
    const Raux = c.i32_const(module.alloc(n8));
    const C = c.getLocal("cc");
    const R = c.getLocal("rr");
    const pr1 = module.alloc(n8 * 2);
    const R1 = c.i32_const(pr1);
    const R2 = c.i32_const(pr1 + n8);
    f.addCode(c.if(
      c.getLocal("c"),
      c.setLocal("cc", c.getLocal("c")),
      c.setLocal("cc", Caux)
    ));
    f.addCode(c.if(
      c.getLocal("r"),
      c.setLocal("rr", c.getLocal("r")),
      c.setLocal("rr", Raux)
    ));
    f.addCode(c.call(prefix + "_copy", c.getLocal("x"), R));
    f.addCode(c.call(prefix + "_copy", c.getLocal("y"), Y));
    f.addCode(c.call(prefix + "_zero", C));
    f.addCode(c.call(prefix + "_zero", R1));
    f.addCode(c.setLocal("eX", c.i32_const(n8 - 1)));
    f.addCode(c.setLocal("eY", c.i32_const(n8 - 1)));
    f.addCode(c.block(c.loop(
      c.br_if(
        1,
        c.i32_or(
          c.i32_load8_u(
            c.i32_add(Y, c.getLocal("eY")),
            0,
            0
          ),
          c.i32_eq(
            c.getLocal("eY"),
            c.i32_const(3)
          )
        )
      ),
      c.setLocal("eY", c.i32_sub(c.getLocal("eY"), c.i32_const(1))),
      c.br(0)
    )));
    f.addCode(
      c.setLocal(
        "sy",
        c.i64_add(
          c.i64_load32_u(
            c.i32_sub(
              c.i32_add(Y, c.getLocal("eY")),
              c.i32_const(3)
            ),
            0,
            0
          ),
          c.i64_const(1)
        )
      )
    );
    f.addCode(
      c.if(
        c.i64_eq(
          c.getLocal("sy"),
          c.i64_const(1)
        ),
        c.drop(c.i64_div_u(c.i64_const(0), c.i64_const(0)))
      )
    );
    f.addCode(c.block(c.loop(
      // while (eX>7)&&(Y[eX]==0) ex--;
      c.block(c.loop(
        c.br_if(
          1,
          c.i32_or(
            c.i32_load8_u(
              c.i32_add(R, c.getLocal("eX")),
              0,
              0
            ),
            c.i32_eq(
              c.getLocal("eX"),
              c.i32_const(7)
            )
          )
        ),
        c.setLocal("eX", c.i32_sub(c.getLocal("eX"), c.i32_const(1))),
        c.br(0)
      )),
      c.setLocal(
        "sx",
        c.i64_load(
          c.i32_sub(
            c.i32_add(R, c.getLocal("eX")),
            c.i32_const(7)
          ),
          0,
          0
        )
      ),
      c.setLocal(
        "sx",
        c.i64_div_u(
          c.getLocal("sx"),
          c.getLocal("sy")
        )
      ),
      c.setLocal(
        "ec",
        c.i32_sub(
          c.i32_sub(
            c.getLocal("eX"),
            c.getLocal("eY")
          ),
          c.i32_const(4)
        )
      ),
      // While greater than 32 bits or ec is neg, shr and inc exp
      c.block(c.loop(
        c.br_if(
          1,
          c.i32_and(
            c.i64_eqz(
              c.i64_and(
                c.getLocal("sx"),
                c.i64_const("0xFFFFFFFF00000000")
              )
            ),
            c.i32_ge_s(
              c.getLocal("ec"),
              c.i32_const(0)
            )
          )
        ),
        c.setLocal(
          "sx",
          c.i64_shr_u(
            c.getLocal("sx"),
            c.i64_const(8)
          )
        ),
        c.setLocal(
          "ec",
          c.i32_add(
            c.getLocal("ec"),
            c.i32_const(1)
          )
        ),
        c.br(0)
      )),
      c.if(
        c.i64_eqz(c.getLocal("sx")),
        [
          ...c.br_if(
            2,
            c.i32_eqz(c.call(prefix + "_gte", R, Y))
          ),
          ...c.setLocal("sx", c.i64_const(1)),
          ...c.setLocal("ec", c.i32_const(0))
        ]
      ),
      c.call(prefix + "__mul1", Y, c.getLocal("sx"), R2),
      c.drop(c.call(
        prefix + "_sub",
        R,
        c.i32_sub(R2, c.getLocal("ec")),
        R
      )),
      c.call(
        prefix + "__add1",
        c.i32_add(C, c.getLocal("ec")),
        c.getLocal("sx")
      ),
      c.br(0)
    )));
  }
  function buildInverseMod() {
    const f = module.addFunction(prefix + "_inverseMod");
    f.addParam("px", "i32");
    f.addParam("pm", "i32");
    f.addParam("pr", "i32");
    f.addLocal("t", "i32");
    f.addLocal("newt", "i32");
    f.addLocal("r", "i32");
    f.addLocal("qq", "i32");
    f.addLocal("qr", "i32");
    f.addLocal("newr", "i32");
    f.addLocal("swp", "i32");
    f.addLocal("x", "i32");
    f.addLocal("signt", "i32");
    f.addLocal("signnewt", "i32");
    f.addLocal("signx", "i32");
    const c = f.getCodeBuilder();
    const aux1 = c.i32_const(module.alloc(n8));
    const aux2 = c.i32_const(module.alloc(n8));
    const aux3 = c.i32_const(module.alloc(n8));
    const aux4 = c.i32_const(module.alloc(n8));
    const aux5 = c.i32_const(module.alloc(n8));
    const aux6 = c.i32_const(module.alloc(n8));
    const mulBuff = c.i32_const(module.alloc(n8 * 2));
    const aux7 = c.i32_const(module.alloc(n8));
    f.addCode(
      c.setLocal("t", aux1),
      c.call(prefix + "_zero", aux1),
      c.setLocal("signt", c.i32_const(0))
    );
    f.addCode(
      c.setLocal("r", aux2),
      c.call(prefix + "_copy", c.getLocal("pm"), aux2)
    );
    f.addCode(
      c.setLocal("newt", aux3),
      c.call(prefix + "_one", aux3),
      c.setLocal("signnewt", c.i32_const(0))
    );
    f.addCode(
      c.setLocal("newr", aux4),
      c.call(prefix + "_copy", c.getLocal("px"), aux4)
    );
    f.addCode(c.setLocal("qq", aux5));
    f.addCode(c.setLocal("qr", aux6));
    f.addCode(c.setLocal("x", aux7));
    f.addCode(c.block(c.loop(
      c.br_if(
        1,
        c.call(prefix + "_isZero", c.getLocal("newr"))
      ),
      c.call(prefix + "_div", c.getLocal("r"), c.getLocal("newr"), c.getLocal("qq"), c.getLocal("qr")),
      c.call(prefix + "_mul", c.getLocal("qq"), c.getLocal("newt"), mulBuff),
      c.if(
        c.getLocal("signt"),
        c.if(
          c.getLocal("signnewt"),
          c.if(
            c.call(prefix + "_gte", mulBuff, c.getLocal("t")),
            [
              ...c.drop(c.call(prefix + "_sub", mulBuff, c.getLocal("t"), c.getLocal("x"))),
              ...c.setLocal("signx", c.i32_const(0))
            ],
            [
              ...c.drop(c.call(prefix + "_sub", c.getLocal("t"), mulBuff, c.getLocal("x"))),
              ...c.setLocal("signx", c.i32_const(1))
            ]
          ),
          [
            ...c.drop(c.call(prefix + "_add", mulBuff, c.getLocal("t"), c.getLocal("x"))),
            ...c.setLocal("signx", c.i32_const(1))
          ]
        ),
        c.if(
          c.getLocal("signnewt"),
          [
            ...c.drop(c.call(prefix + "_add", mulBuff, c.getLocal("t"), c.getLocal("x"))),
            ...c.setLocal("signx", c.i32_const(0))
          ],
          c.if(
            c.call(prefix + "_gte", c.getLocal("t"), mulBuff),
            [
              ...c.drop(c.call(prefix + "_sub", c.getLocal("t"), mulBuff, c.getLocal("x"))),
              ...c.setLocal("signx", c.i32_const(0))
            ],
            [
              ...c.drop(c.call(prefix + "_sub", mulBuff, c.getLocal("t"), c.getLocal("x"))),
              ...c.setLocal("signx", c.i32_const(1))
            ]
          )
        )
      ),
      c.setLocal("swp", c.getLocal("t")),
      c.setLocal("t", c.getLocal("newt")),
      c.setLocal("newt", c.getLocal("x")),
      c.setLocal("x", c.getLocal("swp")),
      c.setLocal("signt", c.getLocal("signnewt")),
      c.setLocal("signnewt", c.getLocal("signx")),
      c.setLocal("swp", c.getLocal("r")),
      c.setLocal("r", c.getLocal("newr")),
      c.setLocal("newr", c.getLocal("qr")),
      c.setLocal("qr", c.getLocal("swp")),
      c.br(0)
    )));
    f.addCode(c.if(
      c.getLocal("signt"),
      c.drop(c.call(prefix + "_sub", c.getLocal("pm"), c.getLocal("t"), c.getLocal("pr"))),
      c.call(prefix + "_copy", c.getLocal("t"), c.getLocal("pr"))
    ));
  }
  buildCopy();
  buildZero();
  buildIsZero();
  buildOne();
  buildEq();
  buildGte();
  buildAdd();
  buildSub();
  buildMul();
  buildSquare();
  buildSquareOld();
  buildDiv();
  buildInverseMod();
  module.exportFunction(prefix + "_copy");
  module.exportFunction(prefix + "_zero");
  module.exportFunction(prefix + "_one");
  module.exportFunction(prefix + "_isZero");
  module.exportFunction(prefix + "_eq");
  module.exportFunction(prefix + "_gte");
  module.exportFunction(prefix + "_add");
  module.exportFunction(prefix + "_sub");
  module.exportFunction(prefix + "_mul");
  module.exportFunction(prefix + "_square");
  module.exportFunction(prefix + "_squareOld");
  module.exportFunction(prefix + "_div");
  module.exportFunction(prefix + "_inverseMod");
  return prefix;
};
var build_timesscalar = function buildTimesScalar(module, fnName, elementLen, opAB, opAA, opCopy, opInit) {
  const f = module.addFunction(fnName);
  f.addParam("base", "i32");
  f.addParam("scalar", "i32");
  f.addParam("scalarLength", "i32");
  f.addParam("r", "i32");
  f.addLocal("i", "i32");
  f.addLocal("b", "i32");
  const c = f.getCodeBuilder();
  const aux = c.i32_const(module.alloc(elementLen));
  f.addCode(
    c.if(
      c.i32_eqz(c.getLocal("scalarLength")),
      [
        ...c.call(opInit, c.getLocal("r")),
        ...c.ret([])
      ]
    )
  );
  f.addCode(c.call(opCopy, c.getLocal("base"), aux));
  f.addCode(c.call(opInit, c.getLocal("r")));
  f.addCode(c.setLocal("i", c.getLocal("scalarLength")));
  f.addCode(c.block(c.loop(
    c.setLocal("i", c.i32_sub(c.getLocal("i"), c.i32_const(1))),
    c.setLocal(
      "b",
      c.i32_load8_u(
        c.i32_add(
          c.getLocal("scalar"),
          c.getLocal("i")
        )
      )
    ),
    ...innerLoop(),
    c.br_if(1, c.i32_eqz(c.getLocal("i"))),
    c.br(0)
  )));
  function innerLoop() {
    const code = [];
    for (let i = 0; i < 8; i++) {
      code.push(
        ...c.call(opAA, c.getLocal("r"), c.getLocal("r")),
        ...c.if(
          c.i32_ge_u(c.getLocal("b"), c.i32_const(128 >> i)),
          [
            ...c.setLocal(
              "b",
              c.i32_sub(
                c.getLocal("b"),
                c.i32_const(128 >> i)
              )
            ),
            ...c.call(opAB, c.getLocal("r"), aux, c.getLocal("r"))
          ]
        )
      );
    }
    return code;
  }
};
var build_batchinverse = buildBatchInverse$3;
function buildBatchInverse$3(module, prefix) {
  const n8 = module.modules[prefix].n64 * 8;
  const f = module.addFunction(prefix + "_batchInverse");
  f.addParam("pIn", "i32");
  f.addParam("inStep", "i32");
  f.addParam("n", "i32");
  f.addParam("pOut", "i32");
  f.addParam("outStep", "i32");
  f.addLocal("itAux", "i32");
  f.addLocal("itIn", "i32");
  f.addLocal("itOut", "i32");
  f.addLocal("i", "i32");
  const c = f.getCodeBuilder();
  const AUX = c.i32_const(module.alloc(n8));
  f.addCode(
    c.setLocal("itAux", c.i32_load(c.i32_const(0))),
    c.i32_store(
      c.i32_const(0),
      c.i32_add(
        c.getLocal("itAux"),
        c.i32_mul(
          c.i32_add(
            c.getLocal("n"),
            c.i32_const(1)
          ),
          c.i32_const(n8)
        )
      )
    )
  );
  f.addCode(
    // aux[0] = a;
    c.call(prefix + "_one", c.getLocal("itAux")),
    // for (i=0;i<n;i++) aux[i] = aux[i-1]*in[i]
    c.setLocal("itIn", c.getLocal("pIn")),
    c.setLocal("itAux", c.i32_add(c.getLocal("itAux"), c.i32_const(n8))),
    c.setLocal("i", c.i32_const(0)),
    c.block(c.loop(
      c.br_if(1, c.i32_eq(c.getLocal("i"), c.getLocal("n"))),
      c.if(
        c.call(prefix + "_isZero", c.getLocal("itIn")),
        c.call(
          prefix + "_copy",
          c.i32_sub(c.getLocal("itAux"), c.i32_const(n8)),
          c.getLocal("itAux")
        ),
        c.call(
          prefix + "_mul",
          c.getLocal("itIn"),
          c.i32_sub(c.getLocal("itAux"), c.i32_const(n8)),
          c.getLocal("itAux")
        )
      ),
      c.setLocal("itIn", c.i32_add(c.getLocal("itIn"), c.getLocal("inStep"))),
      c.setLocal("itAux", c.i32_add(c.getLocal("itAux"), c.i32_const(n8))),
      c.setLocal("i", c.i32_add(c.getLocal("i"), c.i32_const(1))),
      c.br(0)
    )),
    // point to the last
    c.setLocal("itIn", c.i32_sub(c.getLocal("itIn"), c.getLocal("inStep"))),
    c.setLocal("itAux", c.i32_sub(c.getLocal("itAux"), c.i32_const(n8))),
    // itOut = pOut + (n-1)*stepOut   // Point to the last
    c.setLocal(
      "itOut",
      c.i32_add(
        c.getLocal("pOut"),
        c.i32_mul(
          c.i32_sub(c.getLocal("n"), c.i32_const(1)),
          c.getLocal("outStep")
        )
      )
    ),
    // aux[n-1] = 1/aux[n-1]
    c.call(prefix + "_inverse", c.getLocal("itAux"), c.getLocal("itAux")),
    c.block(c.loop(
      c.br_if(1, c.i32_eqz(c.getLocal("i"))),
      c.if(
        c.call(prefix + "_isZero", c.getLocal("itIn")),
        [
          ...c.call(
            prefix + "_copy",
            c.getLocal("itAux"),
            c.i32_sub(c.getLocal("itAux"), c.i32_const(n8))
          ),
          ...c.call(
            prefix + "_zero",
            c.getLocal("itOut")
          )
        ],
        [
          ...c.call(prefix + "_copy", c.i32_sub(c.getLocal("itAux"), c.i32_const(n8)), AUX),
          ...c.call(
            prefix + "_mul",
            c.getLocal("itAux"),
            c.getLocal("itIn"),
            c.i32_sub(c.getLocal("itAux"), c.i32_const(n8))
          ),
          ...c.call(
            prefix + "_mul",
            c.getLocal("itAux"),
            AUX,
            c.getLocal("itOut")
          )
        ]
      ),
      c.setLocal("itIn", c.i32_sub(c.getLocal("itIn"), c.getLocal("inStep"))),
      c.setLocal("itOut", c.i32_sub(c.getLocal("itOut"), c.getLocal("outStep"))),
      c.setLocal("itAux", c.i32_sub(c.getLocal("itAux"), c.i32_const(n8))),
      c.setLocal("i", c.i32_sub(c.getLocal("i"), c.i32_const(1))),
      c.br(0)
    ))
  );
  f.addCode(
    c.i32_store(
      c.i32_const(0),
      c.getLocal("itAux")
    )
  );
}
var build_batchconvertion = buildBatchConvertion$3;
function buildBatchConvertion$3(module, fnName, internalFnName, sizeIn, sizeOut, reverse) {
  if (typeof reverse === "undefined") {
    if (sizeIn < sizeOut) {
      reverse = true;
    } else {
      reverse = false;
    }
  }
  const f = module.addFunction(fnName);
  f.addParam("pIn", "i32");
  f.addParam("n", "i32");
  f.addParam("pOut", "i32");
  f.addLocal("i", "i32");
  f.addLocal("itIn", "i32");
  f.addLocal("itOut", "i32");
  const c = f.getCodeBuilder();
  if (reverse) {
    f.addCode(
      c.setLocal(
        "itIn",
        c.i32_add(
          c.getLocal("pIn"),
          c.i32_mul(
            c.i32_sub(
              c.getLocal("n"),
              c.i32_const(1)
            ),
            c.i32_const(sizeIn)
          )
        )
      ),
      c.setLocal(
        "itOut",
        c.i32_add(
          c.getLocal("pOut"),
          c.i32_mul(
            c.i32_sub(
              c.getLocal("n"),
              c.i32_const(1)
            ),
            c.i32_const(sizeOut)
          )
        )
      ),
      c.setLocal("i", c.i32_const(0)),
      c.block(c.loop(
        c.br_if(1, c.i32_eq(c.getLocal("i"), c.getLocal("n"))),
        c.call(internalFnName, c.getLocal("itIn"), c.getLocal("itOut")),
        c.setLocal("itIn", c.i32_sub(c.getLocal("itIn"), c.i32_const(sizeIn))),
        c.setLocal("itOut", c.i32_sub(c.getLocal("itOut"), c.i32_const(sizeOut))),
        c.setLocal("i", c.i32_add(c.getLocal("i"), c.i32_const(1))),
        c.br(0)
      ))
    );
  } else {
    f.addCode(
      c.setLocal("itIn", c.getLocal("pIn")),
      c.setLocal("itOut", c.getLocal("pOut")),
      c.setLocal("i", c.i32_const(0)),
      c.block(c.loop(
        c.br_if(1, c.i32_eq(c.getLocal("i"), c.getLocal("n"))),
        c.call(internalFnName, c.getLocal("itIn"), c.getLocal("itOut")),
        c.setLocal("itIn", c.i32_add(c.getLocal("itIn"), c.i32_const(sizeIn))),
        c.setLocal("itOut", c.i32_add(c.getLocal("itOut"), c.i32_const(sizeOut))),
        c.setLocal("i", c.i32_add(c.getLocal("i"), c.i32_const(1))),
        c.br(0)
      ))
    );
  }
}
var build_batchop = buildBatchConvertion$2;
function buildBatchConvertion$2(module, fnName, internalFnName, sizeIn, sizeOut, reverse) {
  if (typeof reverse === "undefined") {
    if (sizeIn < sizeOut) {
      reverse = true;
    } else {
      reverse = false;
    }
  }
  const f = module.addFunction(fnName);
  f.addParam("pIn1", "i32");
  f.addParam("pIn2", "i32");
  f.addParam("n", "i32");
  f.addParam("pOut", "i32");
  f.addLocal("i", "i32");
  f.addLocal("itIn1", "i32");
  f.addLocal("itIn2", "i32");
  f.addLocal("itOut", "i32");
  const c = f.getCodeBuilder();
  if (reverse) {
    f.addCode(
      c.setLocal(
        "itIn1",
        c.i32_add(
          c.getLocal("pIn1"),
          c.i32_mul(
            c.i32_sub(
              c.getLocal("n"),
              c.i32_const(1)
            ),
            c.i32_const(sizeIn)
          )
        )
      ),
      c.setLocal(
        "itIn2",
        c.i32_add(
          c.getLocal("pIn2"),
          c.i32_mul(
            c.i32_sub(
              c.getLocal("n"),
              c.i32_const(1)
            ),
            c.i32_const(sizeIn)
          )
        )
      ),
      c.setLocal(
        "itOut",
        c.i32_add(
          c.getLocal("pOut"),
          c.i32_mul(
            c.i32_sub(
              c.getLocal("n"),
              c.i32_const(1)
            ),
            c.i32_const(sizeOut)
          )
        )
      ),
      c.setLocal("i", c.i32_const(0)),
      c.block(c.loop(
        c.br_if(1, c.i32_eq(c.getLocal("i"), c.getLocal("n"))),
        c.call(internalFnName, c.getLocal("itIn1"), c.getLocal("itIn2"), c.getLocal("itOut")),
        c.setLocal("itIn1", c.i32_sub(c.getLocal("itIn1"), c.i32_const(sizeIn))),
        c.setLocal("itIn2", c.i32_sub(c.getLocal("itIn2"), c.i32_const(sizeIn))),
        c.setLocal("itOut", c.i32_sub(c.getLocal("itOut"), c.i32_const(sizeOut))),
        c.setLocal("i", c.i32_add(c.getLocal("i"), c.i32_const(1))),
        c.br(0)
      ))
    );
  } else {
    f.addCode(
      c.setLocal("itIn1", c.getLocal("pIn1")),
      c.setLocal("itIn2", c.getLocal("pIn2")),
      c.setLocal("itOut", c.getLocal("pOut")),
      c.setLocal("i", c.i32_const(0)),
      c.block(c.loop(
        c.br_if(1, c.i32_eq(c.getLocal("i"), c.getLocal("n"))),
        c.call(internalFnName, c.getLocal("itIn1"), c.getLocal("itIn2"), c.getLocal("itOut")),
        c.setLocal("itIn1", c.i32_add(c.getLocal("itIn1"), c.i32_const(sizeIn))),
        c.setLocal("itIn2", c.i32_add(c.getLocal("itIn2"), c.i32_const(sizeIn))),
        c.setLocal("itOut", c.i32_add(c.getLocal("itOut"), c.i32_const(sizeOut))),
        c.setLocal("i", c.i32_add(c.getLocal("i"), c.i32_const(1))),
        c.br(0)
      ))
    );
  }
}
var bigint = {};
function compare(a, b) {
  return a === b ? 0 : a > b ? 1 : -1;
}
function square$1(n) {
  return n * n;
}
function isOdd$4(n) {
  return n % 2n !== 0n;
}
function isEven(n) {
  return n % 2n === 0n;
}
function isNegative$3(n) {
  return n < 0n;
}
function isPositive(n) {
  return n > 0n;
}
function bitLength$5(n) {
  if (isNegative$3(n)) {
    return n.toString(2).length - 1;
  } else {
    return n.toString(2).length;
  }
}
function abs(n) {
  return n < 0n ? -n : n;
}
function isUnit(n) {
  return abs(n) === 1n;
}
function modInv$3(a, n) {
  var t = 0n, newT = 1n, r = n, newR = abs(a), q, lastT, lastR;
  while (newR !== 0n) {
    q = r / newR;
    lastT = t;
    lastR = r;
    t = newT;
    r = newR;
    newT = lastT - q * newT;
    newR = lastR - q * newR;
  }
  if (!isUnit(r)) throw new Error(a.toString() + " and " + n.toString() + " are not co-prime");
  if (compare(t, 0n) === -1) {
    t = t + n;
  }
  if (isNegative$3(a)) {
    return -t;
  }
  return t;
}
function modPow$2(n, exp2, mod2) {
  if (mod2 === 0n) throw new Error("Cannot take modPow with modulus 0");
  var r = 1n, base = n % mod2;
  if (isNegative$3(exp2)) {
    exp2 = exp2 * -1n;
    base = modInv$3(base, mod2);
  }
  while (isPositive(exp2)) {
    if (base === 0n) return 0n;
    if (isOdd$4(exp2)) r = r * base % mod2;
    exp2 = exp2 / 2n;
    base = square$1(base) % mod2;
  }
  return r;
}
function compareAbs(a, b) {
  a = a >= 0n ? a : -a;
  b = b >= 0n ? b : -b;
  return a === b ? 0 : a > b ? 1 : -1;
}
function isDivisibleBy(a, n) {
  if (n === 0n) return false;
  if (isUnit(n)) return true;
  if (compareAbs(n, 2n) === 0) return isEven(a);
  return a % n === 0n;
}
function isBasicPrime(v) {
  var n = abs(v);
  if (isUnit(n)) return false;
  if (n === 2n || n === 3n || n === 5n) return true;
  if (isEven(n) || isDivisibleBy(n, 3n) || isDivisibleBy(n, 5n)) return false;
  if (n < 49n) return true;
}
function prev(n) {
  return n - 1n;
}
function millerRabinTest(n, a) {
  var nPrev = prev(n), b = nPrev, r = 0, d, i, x;
  while (isEven(b)) b = b / 2n, r++;
  next: for (i = 0; i < a.length; i++) {
    if (n < a[i]) continue;
    x = modPow$2(BigInt(a[i]), b, n);
    if (isUnit(x) || x === nPrev) continue;
    for (d = r - 1; d != 0; d--) {
      x = square$1(x) % n;
      if (isUnit(x)) return false;
      if (x === nPrev) continue next;
    }
    return false;
  }
  return true;
}
function isPrime$1(p) {
  var isPrime2 = isBasicPrime(p);
  if (isPrime2 !== void 0) return isPrime2;
  var n = abs(p);
  var bits2 = bitLength$5(n);
  if (bits2 <= 64)
    return millerRabinTest(n, [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37]);
  var logN = Math.log(2) * Number(bits2);
  var t = Math.ceil(logN);
  for (var a = [], i = 0; i < t; i++) {
    a.push(BigInt(i + 2));
  }
  return millerRabinTest(n, a);
}
bigint.bitLength = bitLength$5;
bigint.isOdd = isOdd$4;
bigint.isNegative = isNegative$3;
bigint.abs = abs;
bigint.isUnit = isUnit;
bigint.compare = compare;
bigint.modInv = modInv$3;
bigint.modPow = modPow$2;
bigint.isPrime = isPrime$1;
bigint.square = square$1;
var buildInt2 = build_int;
var utils$5 = utils$6;
var buildExp$2 = build_timesscalar;
var buildBatchInverse$2 = build_batchinverse;
var buildBatchConvertion$1 = build_batchconvertion;
var buildBatchOp = build_batchop;
var { bitLength: bitLength$4, modInv: modInv$2, modPow: modPow$1, isPrime, isOdd: isOdd$3, square } = bigint;
var build_f1m = function buildF1m(module, _q, _prefix, _intPrefix) {
  const q = BigInt(_q);
  const n64 = Math.floor((bitLength$4(q - 1n) - 1) / 64) + 1;
  const n32 = n64 * 2;
  const n8 = n64 * 8;
  const prefix = _prefix || "f1m";
  if (module.modules[prefix]) return prefix;
  const intPrefix = buildInt2(module, n64, _intPrefix);
  const pq = module.alloc(n8, utils$5.bigInt2BytesLE(q, n8));
  const pR2 = module.alloc(utils$5.bigInt2BytesLE(square(1n << BigInt(n64 * 64)) % q, n8));
  const pOne = module.alloc(utils$5.bigInt2BytesLE((1n << BigInt(n64 * 64)) % q, n8));
  const pZero = module.alloc(utils$5.bigInt2BytesLE(0n, n8));
  const _minusOne = q - 1n;
  const _e = _minusOne >> 1n;
  const pe = module.alloc(n8, utils$5.bigInt2BytesLE(_e, n8));
  const _ePlusOne = _e + 1n;
  const pePlusOne = module.alloc(n8, utils$5.bigInt2BytesLE(_ePlusOne, n8));
  module.modules[prefix] = {
    pq,
    pR2,
    n64,
    q,
    pOne,
    pZero,
    pePlusOne
  };
  function buildOne() {
    const f = module.addFunction(prefix + "_one");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    f.addCode(c.call(intPrefix + "_copy", c.i32_const(pOne), c.getLocal("pr")));
  }
  function buildAdd() {
    const f = module.addFunction(prefix + "_add");
    f.addParam("x", "i32");
    f.addParam("y", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    f.addCode(
      c.if(
        c.call(intPrefix + "_add", c.getLocal("x"), c.getLocal("y"), c.getLocal("r")),
        c.drop(c.call(intPrefix + "_sub", c.getLocal("r"), c.i32_const(pq), c.getLocal("r"))),
        c.if(
          c.call(intPrefix + "_gte", c.getLocal("r"), c.i32_const(pq)),
          c.drop(c.call(intPrefix + "_sub", c.getLocal("r"), c.i32_const(pq), c.getLocal("r")))
        )
      )
    );
  }
  function buildSub() {
    const f = module.addFunction(prefix + "_sub");
    f.addParam("x", "i32");
    f.addParam("y", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    f.addCode(
      c.if(
        c.call(intPrefix + "_sub", c.getLocal("x"), c.getLocal("y"), c.getLocal("r")),
        c.drop(c.call(intPrefix + "_add", c.getLocal("r"), c.i32_const(pq), c.getLocal("r")))
      )
    );
  }
  function buildNeg() {
    const f = module.addFunction(prefix + "_neg");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    f.addCode(
      c.call(prefix + "_sub", c.i32_const(pZero), c.getLocal("x"), c.getLocal("r"))
    );
  }
  function buildIsNegative() {
    const f = module.addFunction(prefix + "_isNegative");
    f.addParam("x", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    const AUX = c.i32_const(module.alloc(n8));
    f.addCode(
      c.call(prefix + "_fromMontgomery", c.getLocal("x"), AUX),
      c.call(intPrefix + "_gte", AUX, c.i32_const(pePlusOne))
    );
  }
  function buildSign() {
    const f = module.addFunction(prefix + "_sign");
    f.addParam("x", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    const AUX = c.i32_const(module.alloc(n8));
    f.addCode(
      c.if(
        c.call(intPrefix + "_isZero", c.getLocal("x")),
        c.ret(c.i32_const(0))
      ),
      c.call(prefix + "_fromMontgomery", c.getLocal("x"), AUX),
      c.if(
        c.call(intPrefix + "_gte", AUX, c.i32_const(pePlusOne)),
        c.ret(c.i32_const(-1))
      ),
      c.ret(c.i32_const(1))
    );
  }
  function buildMReduct() {
    const carries = module.alloc(n32 * n32 * 8);
    const f = module.addFunction(prefix + "_mReduct");
    f.addParam("t", "i32");
    f.addParam("r", "i32");
    f.addLocal("np32", "i64");
    f.addLocal("c", "i64");
    f.addLocal("m", "i64");
    const c = f.getCodeBuilder();
    const np32 = Number(0x100000000n - modInv$2(q, 0x100000000n));
    f.addCode(c.setLocal("np32", c.i64_const(np32)));
    for (let i = 0; i < n32; i++) {
      f.addCode(c.setLocal("c", c.i64_const(0)));
      f.addCode(
        c.setLocal(
          "m",
          c.i64_and(
            c.i64_mul(
              c.i64_load32_u(c.getLocal("t"), i * 4),
              c.getLocal("np32")
            ),
            c.i64_const("0xFFFFFFFF")
          )
        )
      );
      for (let j = 0; j < n32; j++) {
        f.addCode(
          c.setLocal(
            "c",
            c.i64_add(
              c.i64_add(
                c.i64_load32_u(c.getLocal("t"), (i + j) * 4),
                c.i64_shr_u(c.getLocal("c"), c.i64_const(32))
              ),
              c.i64_mul(
                c.i64_load32_u(c.i32_const(pq), j * 4),
                c.getLocal("m")
              )
            )
          )
        );
        f.addCode(
          c.i64_store32(
            c.getLocal("t"),
            (i + j) * 4,
            c.getLocal("c")
          )
        );
      }
      f.addCode(
        c.i64_store32(
          c.i32_const(carries),
          i * 4,
          c.i64_shr_u(c.getLocal("c"), c.i64_const(32))
        )
      );
    }
    f.addCode(
      c.call(
        prefix + "_add",
        c.i32_const(carries),
        c.i32_add(
          c.getLocal("t"),
          c.i32_const(n32 * 4)
        ),
        c.getLocal("r")
      )
    );
  }
  function buildMul() {
    const f = module.addFunction(prefix + "_mul");
    f.addParam("x", "i32");
    f.addParam("y", "i32");
    f.addParam("r", "i32");
    f.addLocal("c0", "i64");
    f.addLocal("c1", "i64");
    f.addLocal("np32", "i64");
    for (let i = 0; i < n32; i++) {
      f.addLocal("x" + i, "i64");
      f.addLocal("y" + i, "i64");
      f.addLocal("m" + i, "i64");
      f.addLocal("q" + i, "i64");
    }
    const c = f.getCodeBuilder();
    const np32 = Number(0x100000000n - modInv$2(q, 0x100000000n));
    f.addCode(c.setLocal("np32", c.i64_const(np32)));
    const loadX = [];
    const loadY = [];
    const loadQ = [];
    function mulij(i, j) {
      let X, Y;
      if (!loadX[i]) {
        X = c.teeLocal("x" + i, c.i64_load32_u(c.getLocal("x"), i * 4));
        loadX[i] = true;
      } else {
        X = c.getLocal("x" + i);
      }
      if (!loadY[j]) {
        Y = c.teeLocal("y" + j, c.i64_load32_u(c.getLocal("y"), j * 4));
        loadY[j] = true;
      } else {
        Y = c.getLocal("y" + j);
      }
      return c.i64_mul(X, Y);
    }
    function mulqm(i, j) {
      let Q, M;
      if (!loadQ[i]) {
        Q = c.teeLocal("q" + i, c.i64_load32_u(c.i32_const(0), pq + i * 4));
        loadQ[i] = true;
      } else {
        Q = c.getLocal("q" + i);
      }
      M = c.getLocal("m" + j);
      return c.i64_mul(Q, M);
    }
    let c0 = "c0";
    let c1 = "c1";
    for (let k = 0; k < n32 * 2 - 1; k++) {
      for (let i = Math.max(0, k - n32 + 1); i <= k && i < n32; i++) {
        const j = k - i;
        f.addCode(
          c.setLocal(
            c0,
            c.i64_add(
              c.i64_and(
                c.getLocal(c0),
                c.i64_const(4294967295)
              ),
              mulij(i, j)
            )
          )
        );
        f.addCode(
          c.setLocal(
            c1,
            c.i64_add(
              c.getLocal(c1),
              c.i64_shr_u(
                c.getLocal(c0),
                c.i64_const(32)
              )
            )
          )
        );
      }
      for (let i = Math.max(1, k - n32 + 1); i <= k && i < n32; i++) {
        const j = k - i;
        f.addCode(
          c.setLocal(
            c0,
            c.i64_add(
              c.i64_and(
                c.getLocal(c0),
                c.i64_const(4294967295)
              ),
              mulqm(i, j)
            )
          )
        );
        f.addCode(
          c.setLocal(
            c1,
            c.i64_add(
              c.getLocal(c1),
              c.i64_shr_u(
                c.getLocal(c0),
                c.i64_const(32)
              )
            )
          )
        );
      }
      if (k < n32) {
        f.addCode(
          c.setLocal(
            "m" + k,
            c.i64_and(
              c.i64_mul(
                c.i64_and(
                  c.getLocal(c0),
                  c.i64_const(4294967295)
                ),
                c.getLocal("np32")
              ),
              c.i64_const("0xFFFFFFFF")
            )
          )
        );
        f.addCode(
          c.setLocal(
            c0,
            c.i64_add(
              c.i64_and(
                c.getLocal(c0),
                c.i64_const(4294967295)
              ),
              mulqm(0, k)
            )
          )
        );
        f.addCode(
          c.setLocal(
            c1,
            c.i64_add(
              c.getLocal(c1),
              c.i64_shr_u(
                c.getLocal(c0),
                c.i64_const(32)
              )
            )
          )
        );
      }
      if (k >= n32) {
        f.addCode(
          c.i64_store32(
            c.getLocal("r"),
            (k - n32) * 4,
            c.getLocal(c0)
          )
        );
      }
      [c0, c1] = [c1, c0];
      f.addCode(
        c.setLocal(
          c1,
          c.i64_shr_u(
            c.getLocal(c0),
            c.i64_const(32)
          )
        )
      );
    }
    f.addCode(
      c.i64_store32(
        c.getLocal("r"),
        n32 * 4 - 4,
        c.getLocal(c0)
      )
    );
    f.addCode(
      c.if(
        c.i32_wrap_i64(c.getLocal(c1)),
        c.drop(c.call(intPrefix + "_sub", c.getLocal("r"), c.i32_const(pq), c.getLocal("r"))),
        c.if(
          c.call(intPrefix + "_gte", c.getLocal("r"), c.i32_const(pq)),
          c.drop(c.call(intPrefix + "_sub", c.getLocal("r"), c.i32_const(pq), c.getLocal("r")))
        )
      )
    );
  }
  function buildSquare() {
    const f = module.addFunction(prefix + "_square");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    f.addLocal("c0", "i64");
    f.addLocal("c1", "i64");
    f.addLocal("c0_old", "i64");
    f.addLocal("c1_old", "i64");
    f.addLocal("np32", "i64");
    for (let i = 0; i < n32; i++) {
      f.addLocal("x" + i, "i64");
      f.addLocal("m" + i, "i64");
      f.addLocal("q" + i, "i64");
    }
    const c = f.getCodeBuilder();
    const np32 = Number(0x100000000n - modInv$2(q, 0x100000000n));
    f.addCode(c.setLocal("np32", c.i64_const(np32)));
    const loadX = [];
    const loadQ = [];
    function mulij(i, j) {
      let X, Y;
      if (!loadX[i]) {
        X = c.teeLocal("x" + i, c.i64_load32_u(c.getLocal("x"), i * 4));
        loadX[i] = true;
      } else {
        X = c.getLocal("x" + i);
      }
      if (!loadX[j]) {
        Y = c.teeLocal("x" + j, c.i64_load32_u(c.getLocal("x"), j * 4));
        loadX[j] = true;
      } else {
        Y = c.getLocal("x" + j);
      }
      return c.i64_mul(X, Y);
    }
    function mulqm(i, j) {
      let Q, M;
      if (!loadQ[i]) {
        Q = c.teeLocal("q" + i, c.i64_load32_u(c.i32_const(0), pq + i * 4));
        loadQ[i] = true;
      } else {
        Q = c.getLocal("q" + i);
      }
      M = c.getLocal("m" + j);
      return c.i64_mul(Q, M);
    }
    let c0 = "c0";
    let c1 = "c1";
    let c0_old = "c0_old";
    let c1_old = "c1_old";
    for (let k = 0; k < n32 * 2 - 1; k++) {
      f.addCode(
        c.setLocal(c0, c.i64_const(0)),
        c.setLocal(c1, c.i64_const(0))
      );
      for (let i = Math.max(0, k - n32 + 1); i < k + 1 >> 1 && i < n32; i++) {
        const j = k - i;
        f.addCode(
          c.setLocal(
            c0,
            c.i64_add(
              c.i64_and(
                c.getLocal(c0),
                c.i64_const(4294967295)
              ),
              mulij(i, j)
            )
          )
        );
        f.addCode(
          c.setLocal(
            c1,
            c.i64_add(
              c.getLocal(c1),
              c.i64_shr_u(
                c.getLocal(c0),
                c.i64_const(32)
              )
            )
          )
        );
      }
      f.addCode(
        c.setLocal(
          c0,
          c.i64_shl(
            c.i64_and(
              c.getLocal(c0),
              c.i64_const(4294967295)
            ),
            c.i64_const(1)
          )
        )
      );
      f.addCode(
        c.setLocal(
          c1,
          c.i64_add(
            c.i64_shl(
              c.getLocal(c1),
              c.i64_const(1)
            ),
            c.i64_shr_u(
              c.getLocal(c0),
              c.i64_const(32)
            )
          )
        )
      );
      if (k % 2 == 0) {
        f.addCode(
          c.setLocal(
            c0,
            c.i64_add(
              c.i64_and(
                c.getLocal(c0),
                c.i64_const(4294967295)
              ),
              mulij(k >> 1, k >> 1)
            )
          )
        );
        f.addCode(
          c.setLocal(
            c1,
            c.i64_add(
              c.getLocal(c1),
              c.i64_shr_u(
                c.getLocal(c0),
                c.i64_const(32)
              )
            )
          )
        );
      }
      if (k > 0) {
        f.addCode(
          c.setLocal(
            c0,
            c.i64_add(
              c.i64_and(
                c.getLocal(c0),
                c.i64_const(4294967295)
              ),
              c.i64_and(
                c.getLocal(c0_old),
                c.i64_const(4294967295)
              )
            )
          )
        );
        f.addCode(
          c.setLocal(
            c1,
            c.i64_add(
              c.i64_add(
                c.getLocal(c1),
                c.i64_shr_u(
                  c.getLocal(c0),
                  c.i64_const(32)
                )
              ),
              c.getLocal(c1_old)
            )
          )
        );
      }
      for (let i = Math.max(1, k - n32 + 1); i <= k && i < n32; i++) {
        const j = k - i;
        f.addCode(
          c.setLocal(
            c0,
            c.i64_add(
              c.i64_and(
                c.getLocal(c0),
                c.i64_const(4294967295)
              ),
              mulqm(i, j)
            )
          )
        );
        f.addCode(
          c.setLocal(
            c1,
            c.i64_add(
              c.getLocal(c1),
              c.i64_shr_u(
                c.getLocal(c0),
                c.i64_const(32)
              )
            )
          )
        );
      }
      if (k < n32) {
        f.addCode(
          c.setLocal(
            "m" + k,
            c.i64_and(
              c.i64_mul(
                c.i64_and(
                  c.getLocal(c0),
                  c.i64_const(4294967295)
                ),
                c.getLocal("np32")
              ),
              c.i64_const("0xFFFFFFFF")
            )
          )
        );
        f.addCode(
          c.setLocal(
            c0,
            c.i64_add(
              c.i64_and(
                c.getLocal(c0),
                c.i64_const(4294967295)
              ),
              mulqm(0, k)
            )
          )
        );
        f.addCode(
          c.setLocal(
            c1,
            c.i64_add(
              c.getLocal(c1),
              c.i64_shr_u(
                c.getLocal(c0),
                c.i64_const(32)
              )
            )
          )
        );
      }
      if (k >= n32) {
        f.addCode(
          c.i64_store32(
            c.getLocal("r"),
            (k - n32) * 4,
            c.getLocal(c0)
          )
        );
      }
      f.addCode(
        c.setLocal(
          c0_old,
          c.getLocal(c1)
        ),
        c.setLocal(
          c1_old,
          c.i64_shr_u(
            c.getLocal(c0_old),
            c.i64_const(32)
          )
        )
      );
    }
    f.addCode(
      c.i64_store32(
        c.getLocal("r"),
        n32 * 4 - 4,
        c.getLocal(c0_old)
      )
    );
    f.addCode(
      c.if(
        c.i32_wrap_i64(c.getLocal(c1_old)),
        c.drop(c.call(intPrefix + "_sub", c.getLocal("r"), c.i32_const(pq), c.getLocal("r"))),
        c.if(
          c.call(intPrefix + "_gte", c.getLocal("r"), c.i32_const(pq)),
          c.drop(c.call(intPrefix + "_sub", c.getLocal("r"), c.i32_const(pq), c.getLocal("r")))
        )
      )
    );
  }
  function buildSquareOld() {
    const f = module.addFunction(prefix + "_squareOld");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    f.addCode(c.call(prefix + "_mul", c.getLocal("x"), c.getLocal("x"), c.getLocal("r")));
  }
  function buildToMontgomery() {
    const f = module.addFunction(prefix + "_toMontgomery");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    f.addCode(c.call(prefix + "_mul", c.getLocal("x"), c.i32_const(pR2), c.getLocal("r")));
  }
  function buildFromMontgomery() {
    const pAux2 = module.alloc(n8 * 2);
    const f = module.addFunction(prefix + "_fromMontgomery");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    f.addCode(c.call(intPrefix + "_copy", c.getLocal("x"), c.i32_const(pAux2)));
    f.addCode(c.call(intPrefix + "_zero", c.i32_const(pAux2 + n8)));
    f.addCode(c.call(prefix + "_mReduct", c.i32_const(pAux2), c.getLocal("r")));
  }
  function buildInverse() {
    const f = module.addFunction(prefix + "_inverse");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    f.addCode(c.call(prefix + "_fromMontgomery", c.getLocal("x"), c.getLocal("r")));
    f.addCode(c.call(intPrefix + "_inverseMod", c.getLocal("r"), c.i32_const(pq), c.getLocal("r")));
    f.addCode(c.call(prefix + "_toMontgomery", c.getLocal("r"), c.getLocal("r")));
  }
  let _nqr = 2n;
  if (isPrime(q)) {
    while (modPow$1(_nqr, _e, q) !== _minusOne) _nqr = _nqr + 1n;
  }
  let s2 = 0;
  let _t = _minusOne;
  while (!isOdd$3(_t) && _t !== 0n) {
    s2++;
    _t = _t >> 1n;
  }
  const pt = module.alloc(n8, utils$5.bigInt2BytesLE(_t, n8));
  const _nqrToT = modPow$1(_nqr, _t, q);
  const pNqrToT = module.alloc(utils$5.bigInt2BytesLE((_nqrToT << BigInt(n64 * 64)) % q, n8));
  const _tPlusOneOver2 = _t + 1n >> 1n;
  const ptPlusOneOver2 = module.alloc(n8, utils$5.bigInt2BytesLE(_tPlusOneOver2, n8));
  function buildSqrt2() {
    const f = module.addFunction(prefix + "_sqrt");
    f.addParam("n", "i32");
    f.addParam("r", "i32");
    f.addLocal("m", "i32");
    f.addLocal("i", "i32");
    f.addLocal("j", "i32");
    const c = f.getCodeBuilder();
    const ONE = c.i32_const(pOne);
    const C = c.i32_const(module.alloc(n8));
    const T = c.i32_const(module.alloc(n8));
    const R = c.i32_const(module.alloc(n8));
    const SQ = c.i32_const(module.alloc(n8));
    const B = c.i32_const(module.alloc(n8));
    f.addCode(
      // If (n==0) return 0
      c.if(
        c.call(prefix + "_isZero", c.getLocal("n")),
        c.ret(
          c.call(prefix + "_zero", c.getLocal("r"))
        )
      ),
      c.setLocal("m", c.i32_const(s2)),
      c.call(prefix + "_copy", c.i32_const(pNqrToT), C),
      c.call(prefix + "_exp", c.getLocal("n"), c.i32_const(pt), c.i32_const(n8), T),
      c.call(prefix + "_exp", c.getLocal("n"), c.i32_const(ptPlusOneOver2), c.i32_const(n8), R),
      c.block(c.loop(
        c.br_if(1, c.call(prefix + "_eq", T, ONE)),
        c.call(prefix + "_square", T, SQ),
        c.setLocal("i", c.i32_const(1)),
        c.block(c.loop(
          c.br_if(1, c.call(prefix + "_eq", SQ, ONE)),
          c.call(prefix + "_square", SQ, SQ),
          c.setLocal("i", c.i32_add(c.getLocal("i"), c.i32_const(1))),
          c.br(0)
        )),
        c.call(prefix + "_copy", C, B),
        c.setLocal("j", c.i32_sub(c.i32_sub(c.getLocal("m"), c.getLocal("i")), c.i32_const(1))),
        c.block(c.loop(
          c.br_if(1, c.i32_eqz(c.getLocal("j"))),
          c.call(prefix + "_square", B, B),
          c.setLocal("j", c.i32_sub(c.getLocal("j"), c.i32_const(1))),
          c.br(0)
        )),
        c.setLocal("m", c.getLocal("i")),
        c.call(prefix + "_square", B, C),
        c.call(prefix + "_mul", T, C, T),
        c.call(prefix + "_mul", R, B, R),
        c.br(0)
      )),
      c.if(
        c.call(prefix + "_isNegative", R),
        c.call(prefix + "_neg", R, c.getLocal("r")),
        c.call(prefix + "_copy", R, c.getLocal("r"))
      )
    );
  }
  function buildIsSquare() {
    const f = module.addFunction(prefix + "_isSquare");
    f.addParam("n", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    const ONE = c.i32_const(pOne);
    const AUX = c.i32_const(module.alloc(n8));
    f.addCode(
      c.if(
        c.call(prefix + "_isZero", c.getLocal("n")),
        c.ret(c.i32_const(1))
      ),
      c.call(prefix + "_exp", c.getLocal("n"), c.i32_const(pe), c.i32_const(n8), AUX),
      c.call(prefix + "_eq", AUX, ONE)
    );
  }
  function buildLoad() {
    const f = module.addFunction(prefix + "_load");
    f.addParam("scalar", "i32");
    f.addParam("scalarLen", "i32");
    f.addParam("r", "i32");
    f.addLocal("p", "i32");
    f.addLocal("l", "i32");
    f.addLocal("i", "i32");
    f.addLocal("j", "i32");
    const c = f.getCodeBuilder();
    const R = c.i32_const(module.alloc(n8));
    const pAux = module.alloc(n8);
    const AUX = c.i32_const(pAux);
    f.addCode(
      c.call(intPrefix + "_zero", c.getLocal("r")),
      c.setLocal("i", c.i32_const(n8)),
      c.setLocal("p", c.getLocal("scalar")),
      c.block(c.loop(
        c.br_if(1, c.i32_gt_u(c.getLocal("i"), c.getLocal("scalarLen"))),
        c.if(
          c.i32_eq(c.getLocal("i"), c.i32_const(n8)),
          c.call(prefix + "_one", R),
          c.call(prefix + "_mul", R, c.i32_const(pR2), R)
        ),
        c.call(prefix + "_mul", c.getLocal("p"), R, AUX),
        c.call(prefix + "_add", c.getLocal("r"), AUX, c.getLocal("r")),
        c.setLocal("p", c.i32_add(c.getLocal("p"), c.i32_const(n8))),
        c.setLocal("i", c.i32_add(c.getLocal("i"), c.i32_const(n8))),
        c.br(0)
      )),
      c.setLocal("l", c.i32_rem_u(c.getLocal("scalarLen"), c.i32_const(n8))),
      c.if(c.i32_eqz(c.getLocal("l")), c.ret([])),
      c.call(intPrefix + "_zero", AUX),
      c.setLocal("j", c.i32_const(0)),
      c.block(c.loop(
        c.br_if(1, c.i32_eq(c.getLocal("j"), c.getLocal("l"))),
        c.i32_store8(
          c.getLocal("j"),
          pAux,
          c.i32_load8_u(c.getLocal("p"))
        ),
        c.setLocal("p", c.i32_add(c.getLocal("p"), c.i32_const(1))),
        c.setLocal("j", c.i32_add(c.getLocal("j"), c.i32_const(1))),
        c.br(0)
      )),
      c.if(
        c.i32_eq(c.getLocal("i"), c.i32_const(n8)),
        c.call(prefix + "_one", R),
        c.call(prefix + "_mul", R, c.i32_const(pR2), R)
      ),
      c.call(prefix + "_mul", AUX, R, AUX),
      c.call(prefix + "_add", c.getLocal("r"), AUX, c.getLocal("r"))
    );
  }
  function buildTimesScalar2() {
    const f = module.addFunction(prefix + "_timesScalar");
    f.addParam("x", "i32");
    f.addParam("scalar", "i32");
    f.addParam("scalarLen", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const AUX = c.i32_const(module.alloc(n8));
    f.addCode(
      c.call(prefix + "_load", c.getLocal("scalar"), c.getLocal("scalarLen"), AUX),
      c.call(prefix + "_toMontgomery", AUX, AUX),
      c.call(prefix + "_mul", c.getLocal("x"), AUX, c.getLocal("r"))
    );
  }
  function buildIsOne() {
    const f = module.addFunction(prefix + "_isOne");
    f.addParam("x", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    f.addCode(
      c.ret(c.call(intPrefix + "_eq", c.getLocal("x"), c.i32_const(pOne)))
    );
  }
  module.exportFunction(intPrefix + "_copy", prefix + "_copy");
  module.exportFunction(intPrefix + "_zero", prefix + "_zero");
  module.exportFunction(intPrefix + "_isZero", prefix + "_isZero");
  module.exportFunction(intPrefix + "_eq", prefix + "_eq");
  buildIsOne();
  buildAdd();
  buildSub();
  buildNeg();
  buildMReduct();
  buildMul();
  buildSquare();
  buildSquareOld();
  buildToMontgomery();
  buildFromMontgomery();
  buildIsNegative();
  buildSign();
  buildInverse();
  buildOne();
  buildLoad();
  buildTimesScalar2();
  buildBatchInverse$2(module, prefix);
  buildBatchConvertion$1(module, prefix + "_batchToMontgomery", prefix + "_toMontgomery", n8, n8);
  buildBatchConvertion$1(module, prefix + "_batchFromMontgomery", prefix + "_fromMontgomery", n8, n8);
  buildBatchConvertion$1(module, prefix + "_batchNeg", prefix + "_neg", n8, n8);
  buildBatchOp(module, prefix + "_batchAdd", prefix + "_add", n8, n8);
  buildBatchOp(module, prefix + "_batchSub", prefix + "_sub", n8, n8);
  buildBatchOp(module, prefix + "_batchMul", prefix + "_mul", n8, n8);
  module.exportFunction(prefix + "_add");
  module.exportFunction(prefix + "_sub");
  module.exportFunction(prefix + "_neg");
  module.exportFunction(prefix + "_isNegative");
  module.exportFunction(prefix + "_isOne");
  module.exportFunction(prefix + "_sign");
  module.exportFunction(prefix + "_mReduct");
  module.exportFunction(prefix + "_mul");
  module.exportFunction(prefix + "_square");
  module.exportFunction(prefix + "_squareOld");
  module.exportFunction(prefix + "_fromMontgomery");
  module.exportFunction(prefix + "_toMontgomery");
  module.exportFunction(prefix + "_inverse");
  module.exportFunction(prefix + "_one");
  module.exportFunction(prefix + "_load");
  module.exportFunction(prefix + "_timesScalar");
  buildExp$2(
    module,
    prefix + "_exp",
    n8,
    prefix + "_mul",
    prefix + "_square",
    intPrefix + "_copy",
    prefix + "_one"
  );
  module.exportFunction(prefix + "_exp");
  module.exportFunction(prefix + "_batchInverse");
  if (isPrime(q)) {
    buildSqrt2();
    buildIsSquare();
    module.exportFunction(prefix + "_sqrt");
    module.exportFunction(prefix + "_isSquare");
  }
  module.exportFunction(prefix + "_batchToMontgomery");
  module.exportFunction(prefix + "_batchFromMontgomery");
  return prefix;
};
var buildF1m$2 = build_f1m;
var { bitLength: bitLength$3 } = bigint;
var build_f1 = function buildF1(module, _q, _prefix, _f1mPrefix, _intPrefix) {
  const q = BigInt(_q);
  const n64 = Math.floor((bitLength$3(q - 1n) - 1) / 64) + 1;
  const n8 = n64 * 8;
  const prefix = _prefix || "f1";
  if (module.modules[prefix]) return prefix;
  module.modules[prefix] = {
    n64
  };
  const intPrefix = _intPrefix || "int";
  const f1mPrefix = buildF1m$2(module, q, _f1mPrefix, intPrefix);
  const pR2 = module.modules[f1mPrefix].pR2;
  const pq = module.modules[f1mPrefix].pq;
  const pePlusOne = module.modules[f1mPrefix].pePlusOne;
  function buildMul() {
    const pAux1 = module.alloc(n8);
    const f = module.addFunction(prefix + "_mul");
    f.addParam("x", "i32");
    f.addParam("y", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    f.addCode(c.call(f1mPrefix + "_mul", c.getLocal("x"), c.getLocal("y"), c.i32_const(pAux1)));
    f.addCode(c.call(f1mPrefix + "_mul", c.i32_const(pAux1), c.i32_const(pR2), c.getLocal("r")));
  }
  function buildSquare() {
    const f = module.addFunction(prefix + "_square");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    f.addCode(c.call(prefix + "_mul", c.getLocal("x"), c.getLocal("x"), c.getLocal("r")));
  }
  function buildInverse() {
    const f = module.addFunction(prefix + "_inverse");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    f.addCode(c.call(intPrefix + "_inverseMod", c.getLocal("x"), c.i32_const(pq), c.getLocal("r")));
  }
  function buildIsNegative() {
    const f = module.addFunction(prefix + "_isNegative");
    f.addParam("x", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    f.addCode(
      c.call(intPrefix + "_gte", c.getLocal("x"), c.i32_const(pePlusOne))
    );
  }
  buildMul();
  buildSquare();
  buildInverse();
  buildIsNegative();
  module.exportFunction(f1mPrefix + "_add", prefix + "_add");
  module.exportFunction(f1mPrefix + "_sub", prefix + "_sub");
  module.exportFunction(f1mPrefix + "_neg", prefix + "_neg");
  module.exportFunction(prefix + "_mul");
  module.exportFunction(prefix + "_square");
  module.exportFunction(prefix + "_inverse");
  module.exportFunction(prefix + "_isNegative");
  module.exportFunction(f1mPrefix + "_copy", prefix + "_copy");
  module.exportFunction(f1mPrefix + "_zero", prefix + "_zero");
  module.exportFunction(f1mPrefix + "_one", prefix + "_one");
  module.exportFunction(f1mPrefix + "_isZero", prefix + "_isZero");
  module.exportFunction(f1mPrefix + "_eq", prefix + "_eq");
  return prefix;
};
var buildExp$1 = build_timesscalar;
var buildBatchInverse$1 = build_batchinverse;
var utils$4 = utils$6;
var build_f2m = function buildF2m(module, mulNonResidueFn, prefix, f1mPrefix) {
  if (module.modules[prefix]) return prefix;
  const f1n8 = module.modules[f1mPrefix].n64 * 8;
  const q = module.modules[f1mPrefix].q;
  module.modules[prefix] = {
    n64: module.modules[f1mPrefix].n64 * 2
  };
  function buildAdd() {
    const f = module.addFunction(prefix + "_add");
    f.addParam("x", "i32");
    f.addParam("y", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const y0 = c.getLocal("y");
    const y1 = c.i32_add(c.getLocal("y"), c.i32_const(f1n8));
    const r0 = c.getLocal("r");
    const r1 = c.i32_add(c.getLocal("r"), c.i32_const(f1n8));
    f.addCode(
      c.call(f1mPrefix + "_add", x0, y0, r0),
      c.call(f1mPrefix + "_add", x1, y1, r1)
    );
  }
  function buildTimesScalar2() {
    const f = module.addFunction(prefix + "_timesScalar");
    f.addParam("x", "i32");
    f.addParam("scalar", "i32");
    f.addParam("scalarLen", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const r0 = c.getLocal("r");
    const r1 = c.i32_add(c.getLocal("r"), c.i32_const(f1n8));
    f.addCode(
      c.call(f1mPrefix + "_timesScalar", x0, c.getLocal("scalar"), c.getLocal("scalarLen"), r0),
      c.call(f1mPrefix + "_timesScalar", x1, c.getLocal("scalar"), c.getLocal("scalarLen"), r1)
    );
  }
  function buildSub() {
    const f = module.addFunction(prefix + "_sub");
    f.addParam("x", "i32");
    f.addParam("y", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const y0 = c.getLocal("y");
    const y1 = c.i32_add(c.getLocal("y"), c.i32_const(f1n8));
    const r0 = c.getLocal("r");
    const r1 = c.i32_add(c.getLocal("r"), c.i32_const(f1n8));
    f.addCode(
      c.call(f1mPrefix + "_sub", x0, y0, r0),
      c.call(f1mPrefix + "_sub", x1, y1, r1)
    );
  }
  function buildNeg() {
    const f = module.addFunction(prefix + "_neg");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const r0 = c.getLocal("r");
    const r1 = c.i32_add(c.getLocal("r"), c.i32_const(f1n8));
    f.addCode(
      c.call(f1mPrefix + "_neg", x0, r0),
      c.call(f1mPrefix + "_neg", x1, r1)
    );
  }
  function buildConjugate() {
    const f = module.addFunction(prefix + "_conjugate");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const r0 = c.getLocal("r");
    const r1 = c.i32_add(c.getLocal("r"), c.i32_const(f1n8));
    f.addCode(
      c.call(f1mPrefix + "_copy", x0, r0),
      c.call(f1mPrefix + "_neg", x1, r1)
    );
  }
  function buildIsNegative() {
    const f = module.addFunction(prefix + "_isNegative");
    f.addParam("x", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    f.addCode(
      c.if(
        c.call(f1mPrefix + "_isZero", x1),
        c.ret(c.call(f1mPrefix + "_isNegative", x0))
      ),
      c.ret(c.call(f1mPrefix + "_isNegative", x1))
    );
  }
  function buildMul() {
    const f = module.addFunction(prefix + "_mul");
    f.addParam("x", "i32");
    f.addParam("y", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const y0 = c.getLocal("y");
    const y1 = c.i32_add(c.getLocal("y"), c.i32_const(f1n8));
    const r0 = c.getLocal("r");
    const r1 = c.i32_add(c.getLocal("r"), c.i32_const(f1n8));
    const A = c.i32_const(module.alloc(f1n8));
    const B = c.i32_const(module.alloc(f1n8));
    const C = c.i32_const(module.alloc(f1n8));
    const D = c.i32_const(module.alloc(f1n8));
    f.addCode(
      c.call(f1mPrefix + "_mul", x0, y0, A),
      // A = x0*y0
      c.call(f1mPrefix + "_mul", x1, y1, B),
      // B = x1*y1
      c.call(f1mPrefix + "_add", x0, x1, C),
      // C = x0 + x1
      c.call(f1mPrefix + "_add", y0, y1, D),
      // D = y0 + y1
      c.call(f1mPrefix + "_mul", C, D, C),
      // C = (x0 + x1)*(y0 + y1) = x0*y0+x0*y1+x1*y0+x1*y1
      //  c.call(f1mPrefix + "_mul", B, c.i32_const(pNonResidue), r0),  // r0 = nr*(x1*y1)
      c.call(mulNonResidueFn, B, r0),
      // r0 = nr*(x1*y1)
      c.call(f1mPrefix + "_add", A, r0, r0),
      // r0 = x0*y0 + nr*(x1*y1)
      c.call(f1mPrefix + "_add", A, B, r1),
      // r1 = x0*y0+x1*y1
      c.call(f1mPrefix + "_sub", C, r1, r1)
      // r1 = x0*y0+x0*y1+x1*y0+x1*y1 - x0*y0+x1*y1 = x0*y1+x1*y0
    );
  }
  function buildMul1() {
    const f = module.addFunction(prefix + "_mul1");
    f.addParam("x", "i32");
    f.addParam("y", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const y = c.getLocal("y");
    const r0 = c.getLocal("r");
    const r1 = c.i32_add(c.getLocal("r"), c.i32_const(f1n8));
    f.addCode(
      c.call(f1mPrefix + "_mul", x0, y, r0),
      // A = x0*y
      c.call(f1mPrefix + "_mul", x1, y, r1)
      // B = x1*y
    );
  }
  function buildSquare() {
    const f = module.addFunction(prefix + "_square");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const r0 = c.getLocal("r");
    const r1 = c.i32_add(c.getLocal("r"), c.i32_const(f1n8));
    const AB = c.i32_const(module.alloc(f1n8));
    const APB = c.i32_const(module.alloc(f1n8));
    const APNB = c.i32_const(module.alloc(f1n8));
    const ABPNAB = c.i32_const(module.alloc(f1n8));
    f.addCode(
      // AB = x0*y1
      c.call(f1mPrefix + "_mul", x0, x1, AB),
      // APB = x0+y1
      c.call(f1mPrefix + "_add", x0, x1, APB),
      // APBN0 = x0 + nr*x1
      c.call(mulNonResidueFn, x1, APNB),
      c.call(f1mPrefix + "_add", x0, APNB, APNB),
      // ABPNAB = ab + nr*ab
      c.call(mulNonResidueFn, AB, ABPNAB),
      c.call(f1mPrefix + "_add", ABPNAB, AB, ABPNAB),
      // r0 = APB * APNB - ABPNAB
      c.call(f1mPrefix + "_mul", APB, APNB, r0),
      c.call(f1mPrefix + "_sub", r0, ABPNAB, r0),
      // r1 = AB + AB
      c.call(f1mPrefix + "_add", AB, AB, r1)
    );
  }
  function buildToMontgomery() {
    const f = module.addFunction(prefix + "_toMontgomery");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const r0 = c.getLocal("r");
    const r1 = c.i32_add(c.getLocal("r"), c.i32_const(f1n8));
    f.addCode(
      c.call(f1mPrefix + "_toMontgomery", x0, r0),
      c.call(f1mPrefix + "_toMontgomery", x1, r1)
    );
  }
  function buildFromMontgomery() {
    const f = module.addFunction(prefix + "_fromMontgomery");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const r0 = c.getLocal("r");
    const r1 = c.i32_add(c.getLocal("r"), c.i32_const(f1n8));
    f.addCode(
      c.call(f1mPrefix + "_fromMontgomery", x0, r0),
      c.call(f1mPrefix + "_fromMontgomery", x1, r1)
    );
  }
  function buildCopy() {
    const f = module.addFunction(prefix + "_copy");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const r0 = c.getLocal("r");
    const r1 = c.i32_add(c.getLocal("r"), c.i32_const(f1n8));
    f.addCode(
      c.call(f1mPrefix + "_copy", x0, r0),
      c.call(f1mPrefix + "_copy", x1, r1)
    );
  }
  function buildZero() {
    const f = module.addFunction(prefix + "_zero");
    f.addParam("x", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    f.addCode(
      c.call(f1mPrefix + "_zero", x0),
      c.call(f1mPrefix + "_zero", x1)
    );
  }
  function buildOne() {
    const f = module.addFunction(prefix + "_one");
    f.addParam("x", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    f.addCode(
      c.call(f1mPrefix + "_one", x0),
      c.call(f1mPrefix + "_zero", x1)
    );
  }
  function buildEq() {
    const f = module.addFunction(prefix + "_eq");
    f.addParam("x", "i32");
    f.addParam("y", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const y0 = c.getLocal("y");
    const y1 = c.i32_add(c.getLocal("y"), c.i32_const(f1n8));
    f.addCode(
      c.i32_and(
        c.call(f1mPrefix + "_eq", x0, y0),
        c.call(f1mPrefix + "_eq", x1, y1)
      )
    );
  }
  function buildIsZero() {
    const f = module.addFunction(prefix + "_isZero");
    f.addParam("x", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    f.addCode(
      c.i32_and(
        c.call(f1mPrefix + "_isZero", x0),
        c.call(f1mPrefix + "_isZero", x1)
      )
    );
  }
  function buildInverse() {
    const f = module.addFunction(prefix + "_inverse");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const r0 = c.getLocal("r");
    const r1 = c.i32_add(c.getLocal("r"), c.i32_const(f1n8));
    const t0 = c.i32_const(module.alloc(f1n8));
    const t1 = c.i32_const(module.alloc(f1n8));
    const t2 = c.i32_const(module.alloc(f1n8));
    const t3 = c.i32_const(module.alloc(f1n8));
    f.addCode(
      c.call(f1mPrefix + "_square", x0, t0),
      c.call(f1mPrefix + "_square", x1, t1),
      // c.call(f1mPrefix+"_mul", t1, c.i32_const(pNonResidue), t2),
      c.call(mulNonResidueFn, t1, t2),
      c.call(f1mPrefix + "_sub", t0, t2, t2),
      c.call(f1mPrefix + "_inverse", t2, t3),
      c.call(f1mPrefix + "_mul", x0, t3, r0),
      c.call(f1mPrefix + "_mul", x1, t3, r1),
      c.call(f1mPrefix + "_neg", r1, r1)
    );
  }
  function buildSign() {
    const f = module.addFunction(prefix + "_sign");
    f.addParam("x", "i32");
    f.addLocal("s", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    f.addCode(
      c.setLocal("s", c.call(f1mPrefix + "_sign", x1)),
      c.if(
        c.getLocal("s"),
        c.ret(c.getLocal("s"))
      ),
      c.ret(c.call(f1mPrefix + "_sign", x0))
    );
  }
  function buildIsOne() {
    const f = module.addFunction(prefix + "_isOne");
    f.addParam("x", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    f.addCode(
      c.ret(c.i32_and(
        c.call(f1mPrefix + "_isOne", x0),
        c.call(f1mPrefix + "_isZero", x1)
      ))
    );
  }
  function buildSqrt2() {
    const f = module.addFunction(prefix + "_sqrt");
    f.addParam("a", "i32");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    const e34 = c.i32_const(module.alloc(utils$4.bigInt2BytesLE((BigInt(q || 0) - 3n) / 4n, f1n8)));
    const e12 = c.i32_const(module.alloc(utils$4.bigInt2BytesLE((BigInt(q || 0) - 1n) / 2n, f1n8)));
    const a = c.getLocal("a");
    const a1 = c.i32_const(module.alloc(f1n8 * 2));
    const alpha = c.i32_const(module.alloc(f1n8 * 2));
    const a0 = c.i32_const(module.alloc(f1n8 * 2));
    const pn1 = module.alloc(f1n8 * 2);
    const n1 = c.i32_const(pn1);
    const n1a = c.i32_const(pn1);
    const n1b = c.i32_const(pn1 + f1n8);
    const x0 = c.i32_const(module.alloc(f1n8 * 2));
    const b = c.i32_const(module.alloc(f1n8 * 2));
    f.addCode(
      c.call(prefix + "_one", n1),
      c.call(prefix + "_neg", n1, n1),
      // const a1 = F.pow(a, F.sqrt_e34);
      c.call(prefix + "_exp", a, e34, c.i32_const(f1n8), a1),
      // const a1 = F.pow(a, F.sqrt_e34);
      c.call(prefix + "_square", a1, alpha),
      c.call(prefix + "_mul", a, alpha, alpha),
      // const a0 = F.mul(F.frobenius(1, alfa), alfa);
      c.call(prefix + "_conjugate", alpha, a0),
      c.call(prefix + "_mul", a0, alpha, a0),
      // if (F.eq(a0, F.negone)) return null;
      c.if(c.call(prefix + "_eq", a0, n1), c.unreachable()),
      // const x0 = F.mul(a1, a);
      c.call(prefix + "_mul", a1, a, x0),
      // if (F.eq(alfa, F.negone)) {
      c.if(
        c.call(prefix + "_eq", alpha, n1),
        [
          // x = F.mul(x0, [F.F.zero, F.F.one]);
          ...c.call(f1mPrefix + "_zero", n1a),
          ...c.call(f1mPrefix + "_one", n1b),
          ...c.call(prefix + "_mul", n1, x0, c.getLocal("pr"))
        ],
        [
          // const b = F.pow(F.add(F.one, alfa), F.sqrt_e12);
          ...c.call(prefix + "_one", b),
          ...c.call(prefix + "_add", b, alpha, b),
          ...c.call(prefix + "_exp", b, e12, c.i32_const(f1n8), b),
          // x = F.mul(b, x0);
          ...c.call(prefix + "_mul", b, x0, c.getLocal("pr"))
        ]
      )
    );
  }
  function buildIsSquare() {
    const f = module.addFunction(prefix + "_isSquare");
    f.addParam("a", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    const e34 = c.i32_const(module.alloc(utils$4.bigInt2BytesLE((BigInt(q || 0) - 3n) / 4n, f1n8)));
    const a = c.getLocal("a");
    const a1 = c.i32_const(module.alloc(f1n8 * 2));
    const alpha = c.i32_const(module.alloc(f1n8 * 2));
    const a0 = c.i32_const(module.alloc(f1n8 * 2));
    const pn1 = module.alloc(f1n8 * 2);
    const n1 = c.i32_const(pn1);
    f.addCode(
      c.call(prefix + "_one", n1),
      c.call(prefix + "_neg", n1, n1),
      // const a1 = F.pow(a, F.sqrt_e34);
      c.call(prefix + "_exp", a, e34, c.i32_const(f1n8), a1),
      // const a1 = F.pow(a, F.sqrt_e34);
      c.call(prefix + "_square", a1, alpha),
      c.call(prefix + "_mul", a, alpha, alpha),
      // const a0 = F.mul(F.frobenius(1, alfa), alfa);
      c.call(prefix + "_conjugate", alpha, a0),
      c.call(prefix + "_mul", a0, alpha, a0),
      // if (F.eq(a0, F.negone)) return null;
      c.if(
        c.call(
          prefix + "_eq",
          a0,
          n1
        ),
        c.ret(c.i32_const(0))
      ),
      c.ret(c.i32_const(1))
    );
  }
  buildIsZero();
  buildIsOne();
  buildZero();
  buildOne();
  buildCopy();
  buildMul();
  buildMul1();
  buildSquare();
  buildAdd();
  buildSub();
  buildNeg();
  buildConjugate();
  buildToMontgomery();
  buildFromMontgomery();
  buildEq();
  buildInverse();
  buildTimesScalar2();
  buildSign();
  buildIsNegative();
  module.exportFunction(prefix + "_isZero");
  module.exportFunction(prefix + "_isOne");
  module.exportFunction(prefix + "_zero");
  module.exportFunction(prefix + "_one");
  module.exportFunction(prefix + "_copy");
  module.exportFunction(prefix + "_mul");
  module.exportFunction(prefix + "_mul1");
  module.exportFunction(prefix + "_square");
  module.exportFunction(prefix + "_add");
  module.exportFunction(prefix + "_sub");
  module.exportFunction(prefix + "_neg");
  module.exportFunction(prefix + "_sign");
  module.exportFunction(prefix + "_conjugate");
  module.exportFunction(prefix + "_fromMontgomery");
  module.exportFunction(prefix + "_toMontgomery");
  module.exportFunction(prefix + "_eq");
  module.exportFunction(prefix + "_inverse");
  buildBatchInverse$1(module, prefix);
  buildExp$1(
    module,
    prefix + "_exp",
    f1n8 * 2,
    prefix + "_mul",
    prefix + "_square",
    prefix + "_copy",
    prefix + "_one"
  );
  buildSqrt2();
  buildIsSquare();
  module.exportFunction(prefix + "_exp");
  module.exportFunction(prefix + "_timesScalar");
  module.exportFunction(prefix + "_batchInverse");
  module.exportFunction(prefix + "_sqrt");
  module.exportFunction(prefix + "_isSquare");
  module.exportFunction(prefix + "_isNegative");
  return prefix;
};
var buildExp = build_timesscalar;
var buildBatchInverse = build_batchinverse;
var build_f3m = function buildF3m(module, mulNonResidueFn, prefix, f1mPrefix) {
  if (module.modules[prefix]) return prefix;
  const f1n8 = module.modules[f1mPrefix].n64 * 8;
  module.modules[prefix] = {
    n64: module.modules[f1mPrefix].n64 * 3
  };
  function buildAdd() {
    const f = module.addFunction(prefix + "_add");
    f.addParam("x", "i32");
    f.addParam("y", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const x2 = c.i32_add(c.getLocal("x"), c.i32_const(2 * f1n8));
    const y0 = c.getLocal("y");
    const y1 = c.i32_add(c.getLocal("y"), c.i32_const(f1n8));
    const y2 = c.i32_add(c.getLocal("y"), c.i32_const(2 * f1n8));
    const r0 = c.getLocal("r");
    const r1 = c.i32_add(c.getLocal("r"), c.i32_const(f1n8));
    const r2 = c.i32_add(c.getLocal("r"), c.i32_const(2 * f1n8));
    f.addCode(
      c.call(f1mPrefix + "_add", x0, y0, r0),
      c.call(f1mPrefix + "_add", x1, y1, r1),
      c.call(f1mPrefix + "_add", x2, y2, r2)
    );
  }
  function buildTimesScalar2() {
    const f = module.addFunction(prefix + "_timesScalar");
    f.addParam("x", "i32");
    f.addParam("scalar", "i32");
    f.addParam("scalarLen", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const x2 = c.i32_add(c.getLocal("x"), c.i32_const(2 * f1n8));
    const r0 = c.getLocal("r");
    const r1 = c.i32_add(c.getLocal("r"), c.i32_const(f1n8));
    const r2 = c.i32_add(c.getLocal("r"), c.i32_const(2 * f1n8));
    f.addCode(
      c.call(f1mPrefix + "_timesScalar", x0, c.getLocal("scalar"), c.getLocal("scalarLen"), r0),
      c.call(f1mPrefix + "_timesScalar", x1, c.getLocal("scalar"), c.getLocal("scalarLen"), r1),
      c.call(f1mPrefix + "_timesScalar", x2, c.getLocal("scalar"), c.getLocal("scalarLen"), r2)
    );
  }
  function buildSub() {
    const f = module.addFunction(prefix + "_sub");
    f.addParam("x", "i32");
    f.addParam("y", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const x2 = c.i32_add(c.getLocal("x"), c.i32_const(2 * f1n8));
    const y0 = c.getLocal("y");
    const y1 = c.i32_add(c.getLocal("y"), c.i32_const(f1n8));
    const y2 = c.i32_add(c.getLocal("y"), c.i32_const(2 * f1n8));
    const r0 = c.getLocal("r");
    const r1 = c.i32_add(c.getLocal("r"), c.i32_const(f1n8));
    const r2 = c.i32_add(c.getLocal("r"), c.i32_const(2 * f1n8));
    f.addCode(
      c.call(f1mPrefix + "_sub", x0, y0, r0),
      c.call(f1mPrefix + "_sub", x1, y1, r1),
      c.call(f1mPrefix + "_sub", x2, y2, r2)
    );
  }
  function buildNeg() {
    const f = module.addFunction(prefix + "_neg");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const x2 = c.i32_add(c.getLocal("x"), c.i32_const(2 * f1n8));
    const r0 = c.getLocal("r");
    const r1 = c.i32_add(c.getLocal("r"), c.i32_const(f1n8));
    const r2 = c.i32_add(c.getLocal("r"), c.i32_const(2 * f1n8));
    f.addCode(
      c.call(f1mPrefix + "_neg", x0, r0),
      c.call(f1mPrefix + "_neg", x1, r1),
      c.call(f1mPrefix + "_neg", x2, r2)
    );
  }
  function buildIsNegative() {
    const f = module.addFunction(prefix + "_isNegative");
    f.addParam("x", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const x2 = c.i32_add(c.getLocal("x"), c.i32_const(2 * f1n8));
    f.addCode(
      c.if(
        c.call(f1mPrefix + "_isZero", x2),
        c.if(
          c.call(f1mPrefix + "_isZero", x1),
          c.ret(c.call(f1mPrefix + "_isNegative", x0)),
          c.ret(c.call(f1mPrefix + "_isNegative", x1))
        )
      ),
      c.ret(c.call(f1mPrefix + "_isNegative", x2))
    );
  }
  function buildMul() {
    const f = module.addFunction(prefix + "_mul");
    f.addParam("x", "i32");
    f.addParam("y", "i32");
    f.addParam("r", "i32");
    const cd = f.getCodeBuilder();
    const a = cd.getLocal("x");
    const b = cd.i32_add(cd.getLocal("x"), cd.i32_const(f1n8));
    const c = cd.i32_add(cd.getLocal("x"), cd.i32_const(2 * f1n8));
    const A = cd.getLocal("y");
    const B = cd.i32_add(cd.getLocal("y"), cd.i32_const(f1n8));
    const C = cd.i32_add(cd.getLocal("y"), cd.i32_const(2 * f1n8));
    const r0 = cd.getLocal("r");
    const r1 = cd.i32_add(cd.getLocal("r"), cd.i32_const(f1n8));
    const r2 = cd.i32_add(cd.getLocal("r"), cd.i32_const(2 * f1n8));
    const aA = cd.i32_const(module.alloc(f1n8));
    const bB = cd.i32_const(module.alloc(f1n8));
    const cC = cd.i32_const(module.alloc(f1n8));
    const a_b = cd.i32_const(module.alloc(f1n8));
    const A_B = cd.i32_const(module.alloc(f1n8));
    const a_c = cd.i32_const(module.alloc(f1n8));
    const A_C = cd.i32_const(module.alloc(f1n8));
    const b_c = cd.i32_const(module.alloc(f1n8));
    const B_C = cd.i32_const(module.alloc(f1n8));
    const aA_bB = cd.i32_const(module.alloc(f1n8));
    const aA_cC = cd.i32_const(module.alloc(f1n8));
    const bB_cC = cd.i32_const(module.alloc(f1n8));
    const AUX = cd.i32_const(module.alloc(f1n8));
    f.addCode(
      cd.call(f1mPrefix + "_mul", a, A, aA),
      cd.call(f1mPrefix + "_mul", b, B, bB),
      cd.call(f1mPrefix + "_mul", c, C, cC),
      cd.call(f1mPrefix + "_add", a, b, a_b),
      cd.call(f1mPrefix + "_add", A, B, A_B),
      cd.call(f1mPrefix + "_add", a, c, a_c),
      cd.call(f1mPrefix + "_add", A, C, A_C),
      cd.call(f1mPrefix + "_add", b, c, b_c),
      cd.call(f1mPrefix + "_add", B, C, B_C),
      cd.call(f1mPrefix + "_add", aA, bB, aA_bB),
      cd.call(f1mPrefix + "_add", aA, cC, aA_cC),
      cd.call(f1mPrefix + "_add", bB, cC, bB_cC),
      cd.call(f1mPrefix + "_mul", b_c, B_C, r0),
      cd.call(f1mPrefix + "_sub", r0, bB_cC, r0),
      cd.call(mulNonResidueFn, r0, r0),
      cd.call(f1mPrefix + "_add", aA, r0, r0),
      cd.call(f1mPrefix + "_mul", a_b, A_B, r1),
      cd.call(f1mPrefix + "_sub", r1, aA_bB, r1),
      cd.call(mulNonResidueFn, cC, AUX),
      cd.call(f1mPrefix + "_add", r1, AUX, r1),
      cd.call(f1mPrefix + "_mul", a_c, A_C, r2),
      cd.call(f1mPrefix + "_sub", r2, aA_cC, r2),
      cd.call(f1mPrefix + "_add", r2, bB, r2)
    );
  }
  function buildSquare() {
    const f = module.addFunction(prefix + "_square");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const A = c.getLocal("x");
    const B = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const C = c.i32_add(c.getLocal("x"), c.i32_const(2 * f1n8));
    const r0 = c.getLocal("r");
    const r1 = c.i32_add(c.getLocal("r"), c.i32_const(f1n8));
    const r2 = c.i32_add(c.getLocal("r"), c.i32_const(2 * f1n8));
    const s0 = c.i32_const(module.alloc(f1n8));
    const ab = c.i32_const(module.alloc(f1n8));
    const s1 = c.i32_const(module.alloc(f1n8));
    const s2 = c.i32_const(module.alloc(f1n8));
    const bc = c.i32_const(module.alloc(f1n8));
    const s3 = c.i32_const(module.alloc(f1n8));
    const s4 = c.i32_const(module.alloc(f1n8));
    f.addCode(
      c.call(f1mPrefix + "_square", A, s0),
      c.call(f1mPrefix + "_mul", A, B, ab),
      c.call(f1mPrefix + "_add", ab, ab, s1),
      c.call(f1mPrefix + "_sub", A, B, s2),
      c.call(f1mPrefix + "_add", s2, C, s2),
      c.call(f1mPrefix + "_square", s2, s2),
      c.call(f1mPrefix + "_mul", B, C, bc),
      c.call(f1mPrefix + "_add", bc, bc, s3),
      c.call(f1mPrefix + "_square", C, s4),
      c.call(mulNonResidueFn, s3, r0),
      c.call(f1mPrefix + "_add", s0, r0, r0),
      c.call(mulNonResidueFn, s4, r1),
      c.call(f1mPrefix + "_add", s1, r1, r1),
      c.call(f1mPrefix + "_add", s0, s4, r2),
      c.call(f1mPrefix + "_sub", s3, r2, r2),
      c.call(f1mPrefix + "_add", s2, r2, r2),
      c.call(f1mPrefix + "_add", s1, r2, r2)
    );
  }
  function buildToMontgomery() {
    const f = module.addFunction(prefix + "_toMontgomery");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const x2 = c.i32_add(c.getLocal("x"), c.i32_const(2 * f1n8));
    const r0 = c.getLocal("r");
    const r1 = c.i32_add(c.getLocal("r"), c.i32_const(f1n8));
    const r2 = c.i32_add(c.getLocal("r"), c.i32_const(2 * f1n8));
    f.addCode(
      c.call(f1mPrefix + "_toMontgomery", x0, r0),
      c.call(f1mPrefix + "_toMontgomery", x1, r1),
      c.call(f1mPrefix + "_toMontgomery", x2, r2)
    );
  }
  function buildFromMontgomery() {
    const f = module.addFunction(prefix + "_fromMontgomery");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const x2 = c.i32_add(c.getLocal("x"), c.i32_const(2 * f1n8));
    const r0 = c.getLocal("r");
    const r1 = c.i32_add(c.getLocal("r"), c.i32_const(f1n8));
    const r2 = c.i32_add(c.getLocal("r"), c.i32_const(2 * f1n8));
    f.addCode(
      c.call(f1mPrefix + "_fromMontgomery", x0, r0),
      c.call(f1mPrefix + "_fromMontgomery", x1, r1),
      c.call(f1mPrefix + "_fromMontgomery", x2, r2)
    );
  }
  function buildCopy() {
    const f = module.addFunction(prefix + "_copy");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const x2 = c.i32_add(c.getLocal("x"), c.i32_const(2 * f1n8));
    const r0 = c.getLocal("r");
    const r1 = c.i32_add(c.getLocal("r"), c.i32_const(f1n8));
    const r2 = c.i32_add(c.getLocal("r"), c.i32_const(2 * f1n8));
    f.addCode(
      c.call(f1mPrefix + "_copy", x0, r0),
      c.call(f1mPrefix + "_copy", x1, r1),
      c.call(f1mPrefix + "_copy", x2, r2)
    );
  }
  function buildZero() {
    const f = module.addFunction(prefix + "_zero");
    f.addParam("x", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const x2 = c.i32_add(c.getLocal("x"), c.i32_const(2 * f1n8));
    f.addCode(
      c.call(f1mPrefix + "_zero", x0),
      c.call(f1mPrefix + "_zero", x1),
      c.call(f1mPrefix + "_zero", x2)
    );
  }
  function buildOne() {
    const f = module.addFunction(prefix + "_one");
    f.addParam("x", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const x2 = c.i32_add(c.getLocal("x"), c.i32_const(2 * f1n8));
    f.addCode(
      c.call(f1mPrefix + "_one", x0),
      c.call(f1mPrefix + "_zero", x1),
      c.call(f1mPrefix + "_zero", x2)
    );
  }
  function buildEq() {
    const f = module.addFunction(prefix + "_eq");
    f.addParam("x", "i32");
    f.addParam("y", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const x2 = c.i32_add(c.getLocal("x"), c.i32_const(2 * f1n8));
    const y0 = c.getLocal("y");
    const y1 = c.i32_add(c.getLocal("y"), c.i32_const(f1n8));
    const y2 = c.i32_add(c.getLocal("y"), c.i32_const(2 * f1n8));
    f.addCode(
      c.i32_and(
        c.i32_and(
          c.call(f1mPrefix + "_eq", x0, y0),
          c.call(f1mPrefix + "_eq", x1, y1)
        ),
        c.call(f1mPrefix + "_eq", x2, y2)
      )
    );
  }
  function buildIsZero() {
    const f = module.addFunction(prefix + "_isZero");
    f.addParam("x", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const x2 = c.i32_add(c.getLocal("x"), c.i32_const(2 * f1n8));
    f.addCode(
      c.i32_and(
        c.i32_and(
          c.call(f1mPrefix + "_isZero", x0),
          c.call(f1mPrefix + "_isZero", x1)
        ),
        c.call(f1mPrefix + "_isZero", x2)
      )
    );
  }
  function buildInverse() {
    const f = module.addFunction(prefix + "_inverse");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const x2 = c.i32_add(c.getLocal("x"), c.i32_const(2 * f1n8));
    const r0 = c.getLocal("r");
    const r1 = c.i32_add(c.getLocal("r"), c.i32_const(f1n8));
    const r2 = c.i32_add(c.getLocal("r"), c.i32_const(2 * f1n8));
    const t0 = c.i32_const(module.alloc(f1n8));
    const t1 = c.i32_const(module.alloc(f1n8));
    const t2 = c.i32_const(module.alloc(f1n8));
    const t3 = c.i32_const(module.alloc(f1n8));
    const t4 = c.i32_const(module.alloc(f1n8));
    const t5 = c.i32_const(module.alloc(f1n8));
    const c0 = c.i32_const(module.alloc(f1n8));
    const c1 = c.i32_const(module.alloc(f1n8));
    const c2 = c.i32_const(module.alloc(f1n8));
    const t6 = c.i32_const(module.alloc(f1n8));
    const AUX = c.i32_const(module.alloc(f1n8));
    f.addCode(
      c.call(f1mPrefix + "_square", x0, t0),
      c.call(f1mPrefix + "_square", x1, t1),
      c.call(f1mPrefix + "_square", x2, t2),
      c.call(f1mPrefix + "_mul", x0, x1, t3),
      c.call(f1mPrefix + "_mul", x0, x2, t4),
      c.call(f1mPrefix + "_mul", x1, x2, t5),
      c.call(mulNonResidueFn, t5, c0),
      c.call(f1mPrefix + "_sub", t0, c0, c0),
      c.call(mulNonResidueFn, t2, c1),
      c.call(f1mPrefix + "_sub", c1, t3, c1),
      c.call(f1mPrefix + "_sub", t1, t4, c2),
      c.call(f1mPrefix + "_mul", x2, c1, t6),
      c.call(f1mPrefix + "_mul", x1, c2, AUX),
      c.call(f1mPrefix + "_add", t6, AUX, t6),
      c.call(mulNonResidueFn, t6, t6),
      c.call(f1mPrefix + "_mul", x0, c0, AUX),
      c.call(f1mPrefix + "_add", AUX, t6, t6),
      c.call(f1mPrefix + "_inverse", t6, t6),
      c.call(f1mPrefix + "_mul", t6, c0, r0),
      c.call(f1mPrefix + "_mul", t6, c1, r1),
      c.call(f1mPrefix + "_mul", t6, c2, r2)
    );
  }
  function buildSign() {
    const f = module.addFunction(prefix + "_sign");
    f.addParam("x", "i32");
    f.addLocal("s", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const x2 = c.i32_add(c.getLocal("x"), c.i32_const(2 * f1n8));
    f.addCode(
      c.setLocal("s", c.call(f1mPrefix + "_sign", x2)),
      c.if(
        c.getLocal("s"),
        c.ret(c.getLocal("s"))
      ),
      c.setLocal("s", c.call(f1mPrefix + "_sign", x1)),
      c.if(
        c.getLocal("s"),
        c.ret(c.getLocal("s"))
      ),
      c.ret(c.call(f1mPrefix + "_sign", x0))
    );
  }
  function buildIsOne() {
    const f = module.addFunction(prefix + "_isOne");
    f.addParam("x", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8));
    const x2 = c.i32_add(c.getLocal("x"), c.i32_const(f1n8 * 2));
    f.addCode(
      c.ret(
        c.i32_and(
          c.i32_and(
            c.call(f1mPrefix + "_isOne", x0),
            c.call(f1mPrefix + "_isZero", x1)
          ),
          c.call(f1mPrefix + "_isZero", x2)
        )
      )
    );
  }
  buildIsZero();
  buildIsOne();
  buildZero();
  buildOne();
  buildCopy();
  buildMul();
  buildSquare();
  buildAdd();
  buildSub();
  buildNeg();
  buildSign();
  buildToMontgomery();
  buildFromMontgomery();
  buildEq();
  buildInverse();
  buildTimesScalar2();
  buildIsNegative();
  module.exportFunction(prefix + "_isZero");
  module.exportFunction(prefix + "_isOne");
  module.exportFunction(prefix + "_zero");
  module.exportFunction(prefix + "_one");
  module.exportFunction(prefix + "_copy");
  module.exportFunction(prefix + "_mul");
  module.exportFunction(prefix + "_square");
  module.exportFunction(prefix + "_add");
  module.exportFunction(prefix + "_sub");
  module.exportFunction(prefix + "_neg");
  module.exportFunction(prefix + "_sign");
  module.exportFunction(prefix + "_fromMontgomery");
  module.exportFunction(prefix + "_toMontgomery");
  module.exportFunction(prefix + "_eq");
  module.exportFunction(prefix + "_inverse");
  buildBatchInverse(module, prefix);
  buildExp(
    module,
    prefix + "_exp",
    f1n8 * 3,
    prefix + "_mul",
    prefix + "_square",
    prefix + "_copy",
    prefix + "_one"
  );
  module.exportFunction(prefix + "_exp");
  module.exportFunction(prefix + "_timesScalar");
  module.exportFunction(prefix + "_batchInverse");
  module.exportFunction(prefix + "_isNegative");
  return prefix;
};
var build_timesscalarnaf = function buildTimesScalarNAF(module, fnName, elementLen, opAB, opAA, opAmB, opCopy, opInit) {
  const f = module.addFunction(fnName);
  f.addParam("base", "i32");
  f.addParam("scalar", "i32");
  f.addParam("scalarLength", "i32");
  f.addParam("r", "i32");
  f.addLocal("old0", "i32");
  f.addLocal("nbits", "i32");
  f.addLocal("i", "i32");
  f.addLocal("last", "i32");
  f.addLocal("cur", "i32");
  f.addLocal("carry", "i32");
  f.addLocal("p", "i32");
  const c = f.getCodeBuilder();
  const aux = c.i32_const(module.alloc(elementLen));
  function getBit(IDX) {
    return c.i32_and(
      c.i32_shr_u(
        c.i32_load(
          c.i32_add(
            c.getLocal("scalar"),
            c.i32_and(
              c.i32_shr_u(
                IDX,
                c.i32_const(3)
              ),
              c.i32_const(4294967292)
            )
          )
        ),
        c.i32_and(
          IDX,
          c.i32_const(31)
        )
      ),
      c.i32_const(1)
    );
  }
  function pushBit(b) {
    return [
      ...c.i32_store8(
        c.getLocal("p"),
        c.i32_const(b)
      ),
      ...c.setLocal(
        "p",
        c.i32_add(
          c.getLocal("p"),
          c.i32_const(1)
        )
      )
    ];
  }
  f.addCode(
    c.if(
      c.i32_eqz(c.getLocal("scalarLength")),
      [
        ...c.call(opInit, c.getLocal("r")),
        ...c.ret([])
      ]
    ),
    c.setLocal("nbits", c.i32_shl(c.getLocal("scalarLength"), c.i32_const(3))),
    c.setLocal("old0", c.i32_load(c.i32_const(0))),
    c.setLocal("p", c.getLocal("old0")),
    c.i32_store(
      c.i32_const(0),
      c.i32_and(
        c.i32_add(
          c.i32_add(
            c.getLocal("old0"),
            c.i32_const(32)
          ),
          c.getLocal("nbits")
        ),
        c.i32_const(4294967288)
      )
    ),
    c.setLocal("i", c.i32_const(1)),
    c.setLocal("last", getBit(c.i32_const(0))),
    c.setLocal("carry", c.i32_const(0)),
    c.block(c.loop(
      c.br_if(1, c.i32_eq(c.getLocal("i"), c.getLocal("nbits"))),
      c.setLocal("cur", getBit(c.getLocal("i"))),
      c.if(
        c.getLocal("last"),
        c.if(
          c.getLocal("cur"),
          c.if(
            c.getLocal("carry"),
            [
              ...c.setLocal("last", c.i32_const(0)),
              ...c.setLocal("carry", c.i32_const(1)),
              ...pushBit(1)
            ],
            [
              ...c.setLocal("last", c.i32_const(0)),
              ...c.setLocal("carry", c.i32_const(1)),
              ...pushBit(255)
            ]
          ),
          c.if(
            c.getLocal("carry"),
            [
              ...c.setLocal("last", c.i32_const(0)),
              ...c.setLocal("carry", c.i32_const(1)),
              ...pushBit(255)
            ],
            [
              ...c.setLocal("last", c.i32_const(0)),
              ...c.setLocal("carry", c.i32_const(0)),
              ...pushBit(1)
            ]
          )
        ),
        c.if(
          c.getLocal("cur"),
          c.if(
            c.getLocal("carry"),
            [
              ...c.setLocal("last", c.i32_const(0)),
              ...c.setLocal("carry", c.i32_const(1)),
              ...pushBit(0)
            ],
            [
              ...c.setLocal("last", c.i32_const(1)),
              ...c.setLocal("carry", c.i32_const(0)),
              ...pushBit(0)
            ]
          ),
          c.if(
            c.getLocal("carry"),
            [
              ...c.setLocal("last", c.i32_const(1)),
              ...c.setLocal("carry", c.i32_const(0)),
              ...pushBit(0)
            ],
            [
              ...c.setLocal("last", c.i32_const(0)),
              ...c.setLocal("carry", c.i32_const(0)),
              ...pushBit(0)
            ]
          )
        )
      ),
      c.setLocal("i", c.i32_add(c.getLocal("i"), c.i32_const(1))),
      c.br(0)
    )),
    c.if(
      c.getLocal("last"),
      c.if(
        c.getLocal("carry"),
        [
          ...pushBit(255),
          ...pushBit(0),
          ...pushBit(1)
        ],
        [
          ...pushBit(1)
        ]
      ),
      c.if(
        c.getLocal("carry"),
        [
          ...pushBit(0),
          ...pushBit(1)
        ]
      )
    ),
    c.setLocal("p", c.i32_sub(c.getLocal("p"), c.i32_const(1))),
    // p already points to the last bit
    c.call(opCopy, c.getLocal("base"), aux),
    c.call(opInit, c.getLocal("r")),
    c.block(c.loop(
      c.call(opAA, c.getLocal("r"), c.getLocal("r")),
      c.setLocal(
        "cur",
        c.i32_load8_u(
          c.getLocal("p")
        )
      ),
      c.if(
        c.getLocal("cur"),
        c.if(
          c.i32_eq(c.getLocal("cur"), c.i32_const(1)),
          c.call(opAB, c.getLocal("r"), aux, c.getLocal("r")),
          c.call(opAmB, c.getLocal("r"), aux, c.getLocal("r"))
        )
      ),
      c.br_if(1, c.i32_eq(c.getLocal("old0"), c.getLocal("p"))),
      c.setLocal("p", c.i32_sub(c.getLocal("p"), c.i32_const(1))),
      c.br(0)
    )),
    c.i32_store(c.i32_const(0), c.getLocal("old0"))
  );
};
var build_multiexp = function buildMultiexp(module, prefix, fnName, opAdd, n8b) {
  const n64g = module.modules[prefix].n64;
  const n8g = n64g * 8;
  function buildGetChunk() {
    const f = module.addFunction(fnName + "_getChunk");
    f.addParam("pScalar", "i32");
    f.addParam("scalarSize", "i32");
    f.addParam("startBit", "i32");
    f.addParam("chunkSize", "i32");
    f.addLocal("bitsToEnd", "i32");
    f.addLocal("mask", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    f.addCode(
      c.setLocal(
        "bitsToEnd",
        c.i32_sub(
          c.i32_mul(
            c.getLocal("scalarSize"),
            c.i32_const(8)
          ),
          c.getLocal("startBit")
        )
      ),
      c.if(
        c.i32_gt_s(
          c.getLocal("chunkSize"),
          c.getLocal("bitsToEnd")
        ),
        c.setLocal(
          "mask",
          c.i32_sub(
            c.i32_shl(
              c.i32_const(1),
              c.getLocal("bitsToEnd")
            ),
            c.i32_const(1)
          )
        ),
        c.setLocal(
          "mask",
          c.i32_sub(
            c.i32_shl(
              c.i32_const(1),
              c.getLocal("chunkSize")
            ),
            c.i32_const(1)
          )
        )
      ),
      c.i32_and(
        c.i32_shr_u(
          c.i32_load(
            c.i32_add(
              c.getLocal("pScalar"),
              c.i32_shr_u(
                c.getLocal("startBit"),
                c.i32_const(3)
              )
            ),
            0,
            // offset
            0
            // align to byte.
          ),
          c.i32_and(
            c.getLocal("startBit"),
            c.i32_const(7)
          )
        ),
        c.getLocal("mask")
      )
    );
  }
  function buildMutiexpChunk() {
    const f = module.addFunction(fnName + "_chunk");
    f.addParam("pBases", "i32");
    f.addParam("pScalars", "i32");
    f.addParam("scalarSize", "i32");
    f.addParam("n", "i32");
    f.addParam("startBit", "i32");
    f.addParam("chunkSize", "i32");
    f.addParam("pr", "i32");
    f.addLocal("nChunks", "i32");
    f.addLocal("itScalar", "i32");
    f.addLocal("endScalar", "i32");
    f.addLocal("itBase", "i32");
    f.addLocal("i", "i32");
    f.addLocal("j", "i32");
    f.addLocal("nTable", "i32");
    f.addLocal("pTable", "i32");
    f.addLocal("idx", "i32");
    f.addLocal("pIdxTable", "i32");
    const c = f.getCodeBuilder();
    f.addCode(
      c.if(
        c.i32_eqz(c.getLocal("n")),
        [
          ...c.call(prefix + "_zero", c.getLocal("pr")),
          ...c.ret([])
        ]
      ),
      // Allocate memory
      c.setLocal(
        "nTable",
        c.i32_shl(
          c.i32_const(1),
          c.getLocal("chunkSize")
        )
      ),
      c.setLocal("pTable", c.i32_load(c.i32_const(0))),
      c.i32_store(
        c.i32_const(0),
        c.i32_add(
          c.getLocal("pTable"),
          c.i32_mul(
            c.getLocal("nTable"),
            c.i32_const(n8g)
          )
        )
      ),
      // Reset Table
      c.setLocal("j", c.i32_const(0)),
      c.block(c.loop(
        c.br_if(
          1,
          c.i32_eq(
            c.getLocal("j"),
            c.getLocal("nTable")
          )
        ),
        c.call(
          prefix + "_zero",
          c.i32_add(
            c.getLocal("pTable"),
            c.i32_mul(
              c.getLocal("j"),
              c.i32_const(n8g)
            )
          )
        ),
        c.setLocal("j", c.i32_add(c.getLocal("j"), c.i32_const(1))),
        c.br(0)
      )),
      // Distribute elements
      c.setLocal("itBase", c.getLocal("pBases")),
      c.setLocal("itScalar", c.getLocal("pScalars")),
      c.setLocal(
        "endScalar",
        c.i32_add(
          c.getLocal("pScalars"),
          c.i32_mul(
            c.getLocal("n"),
            c.getLocal("scalarSize")
          )
        )
      ),
      c.block(c.loop(
        c.br_if(
          1,
          c.i32_eq(
            c.getLocal("itScalar"),
            c.getLocal("endScalar")
          )
        ),
        c.setLocal(
          "idx",
          c.call(
            fnName + "_getChunk",
            c.getLocal("itScalar"),
            c.getLocal("scalarSize"),
            c.getLocal("startBit"),
            c.getLocal("chunkSize")
          )
        ),
        c.if(
          c.getLocal("idx"),
          [
            ...c.setLocal(
              "pIdxTable",
              c.i32_add(
                c.getLocal("pTable"),
                c.i32_mul(
                  c.i32_sub(
                    c.getLocal("idx"),
                    c.i32_const(1)
                  ),
                  c.i32_const(n8g)
                )
              )
            ),
            ...c.call(
              opAdd,
              c.getLocal("pIdxTable"),
              c.getLocal("itBase"),
              c.getLocal("pIdxTable")
            )
          ]
        ),
        c.setLocal("itScalar", c.i32_add(c.getLocal("itScalar"), c.getLocal("scalarSize"))),
        c.setLocal("itBase", c.i32_add(c.getLocal("itBase"), c.i32_const(n8b))),
        c.br(0)
      )),
      c.call(fnName + "_reduceTable", c.getLocal("pTable"), c.getLocal("chunkSize")),
      c.call(
        prefix + "_copy",
        c.getLocal("pTable"),
        c.getLocal("pr")
      ),
      c.i32_store(
        c.i32_const(0),
        c.getLocal("pTable")
      )
    );
  }
  function buildMultiexp3() {
    const f = module.addFunction(fnName);
    f.addParam("pBases", "i32");
    f.addParam("pScalars", "i32");
    f.addParam("scalarSize", "i32");
    f.addParam("n", "i32");
    f.addParam("pr", "i32");
    f.addLocal("chunkSize", "i32");
    f.addLocal("nChunks", "i32");
    f.addLocal("itScalar", "i32");
    f.addLocal("endScalar", "i32");
    f.addLocal("itBase", "i32");
    f.addLocal("itBit", "i32");
    f.addLocal("i", "i32");
    f.addLocal("j", "i32");
    f.addLocal("nTable", "i32");
    f.addLocal("pTable", "i32");
    f.addLocal("idx", "i32");
    f.addLocal("pIdxTable", "i32");
    const c = f.getCodeBuilder();
    const aux = c.i32_const(module.alloc(n8g));
    const pTSizes2 = module.alloc([
      17,
      17,
      17,
      17,
      17,
      17,
      17,
      17,
      17,
      17,
      16,
      16,
      15,
      14,
      13,
      13,
      12,
      11,
      10,
      9,
      8,
      7,
      7,
      6,
      5,
      4,
      3,
      2,
      1,
      1,
      1,
      1
    ]);
    f.addCode(
      c.call(prefix + "_zero", c.getLocal("pr")),
      c.if(
        c.i32_eqz(c.getLocal("n")),
        c.ret([])
      ),
      c.setLocal("chunkSize", c.i32_load8_u(c.i32_clz(c.getLocal("n")), pTSizes2)),
      c.setLocal(
        "nChunks",
        c.i32_add(
          c.i32_div_u(
            c.i32_sub(
              c.i32_shl(
                c.getLocal("scalarSize"),
                c.i32_const(3)
              ),
              c.i32_const(1)
            ),
            c.getLocal("chunkSize")
          ),
          c.i32_const(1)
        )
      ),
      // Allocate memory
      c.setLocal(
        "itBit",
        c.i32_mul(
          c.i32_sub(
            c.getLocal("nChunks"),
            c.i32_const(1)
          ),
          c.getLocal("chunkSize")
        )
      ),
      c.block(c.loop(
        c.br_if(
          1,
          c.i32_lt_s(
            c.getLocal("itBit"),
            c.i32_const(0)
          )
        ),
        // Double nChunk times
        c.if(
          c.i32_eqz(c.call(prefix + "_isZero", c.getLocal("pr"))),
          [
            ...c.setLocal("j", c.i32_const(0)),
            ...c.block(c.loop(
              c.br_if(
                1,
                c.i32_eq(
                  c.getLocal("j"),
                  c.getLocal("chunkSize")
                )
              ),
              c.call(prefix + "_double", c.getLocal("pr"), c.getLocal("pr")),
              c.setLocal("j", c.i32_add(c.getLocal("j"), c.i32_const(1))),
              c.br(0)
            ))
          ]
        ),
        c.call(
          fnName + "_chunk",
          c.getLocal("pBases"),
          c.getLocal("pScalars"),
          c.getLocal("scalarSize"),
          c.getLocal("n"),
          c.getLocal("itBit"),
          c.getLocal("chunkSize"),
          aux
        ),
        c.call(
          prefix + "_add",
          c.getLocal("pr"),
          aux,
          c.getLocal("pr")
        ),
        c.setLocal("itBit", c.i32_sub(c.getLocal("itBit"), c.getLocal("chunkSize"))),
        c.br(0)
      ))
    );
  }
  function buildReduceTable() {
    const f = module.addFunction(fnName + "_reduceTable");
    f.addParam("pTable", "i32");
    f.addParam("p", "i32");
    f.addLocal("half", "i32");
    f.addLocal("it1", "i32");
    f.addLocal("it2", "i32");
    f.addLocal("pAcc", "i32");
    const c = f.getCodeBuilder();
    f.addCode(
      c.if(
        c.i32_eq(c.getLocal("p"), c.i32_const(1)),
        c.ret([])
      ),
      c.setLocal(
        "half",
        c.i32_shl(
          c.i32_const(1),
          c.i32_sub(
            c.getLocal("p"),
            c.i32_const(1)
          )
        )
      ),
      c.setLocal("it1", c.getLocal("pTable")),
      c.setLocal(
        "it2",
        c.i32_add(
          c.getLocal("pTable"),
          c.i32_mul(
            c.getLocal("half"),
            c.i32_const(n8g)
          )
        )
      ),
      c.setLocal(
        "pAcc",
        c.i32_sub(
          c.getLocal("it2"),
          c.i32_const(n8g)
        )
      ),
      c.block(c.loop(
        c.br_if(
          1,
          c.i32_eq(
            c.getLocal("it1"),
            c.getLocal("pAcc")
          )
        ),
        c.call(
          prefix + "_add",
          c.getLocal("it1"),
          c.getLocal("it2"),
          c.getLocal("it1")
        ),
        c.call(
          prefix + "_add",
          c.getLocal("pAcc"),
          c.getLocal("it2"),
          c.getLocal("pAcc")
        ),
        c.setLocal("it1", c.i32_add(c.getLocal("it1"), c.i32_const(n8g))),
        c.setLocal("it2", c.i32_add(c.getLocal("it2"), c.i32_const(n8g))),
        c.br(0)
      )),
      c.call(
        fnName + "_reduceTable",
        c.getLocal("pTable"),
        c.i32_sub(
          c.getLocal("p"),
          c.i32_const(1)
        )
      ),
      c.setLocal("p", c.i32_sub(c.getLocal("p"), c.i32_const(1))),
      c.block(c.loop(
        c.br_if(1, c.i32_eqz(c.getLocal("p"))),
        c.call(prefix + "_double", c.getLocal("pAcc"), c.getLocal("pAcc")),
        c.setLocal("p", c.i32_sub(c.getLocal("p"), c.i32_const(1))),
        c.br(0)
      )),
      c.call(prefix + "_add", c.getLocal("pTable"), c.getLocal("pAcc"), c.getLocal("pTable"))
    );
  }
  buildGetChunk();
  buildReduceTable();
  buildMutiexpChunk();
  buildMultiexp3();
  module.exportFunction(fnName);
  module.exportFunction(fnName + "_chunk");
};
var buildTimesScalarNAF2 = build_timesscalarnaf;
var buildBatchConvertion = build_batchconvertion;
var buildMultiexp$1 = build_multiexp;
var build_curve_jacobian_a0 = function buildCurve(module, prefix, prefixField, pB) {
  const n64 = module.modules[prefixField].n64;
  const n8 = n64 * 8;
  if (module.modules[prefix]) return prefix;
  module.modules[prefix] = {
    n64: n64 * 3
  };
  function buildIsZero() {
    const f = module.addFunction(prefix + "_isZero");
    f.addParam("p1", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    f.addCode(c.call(
      prefixField + "_isZero",
      c.i32_add(
        c.getLocal("p1"),
        c.i32_const(n8 * 2)
      )
    ));
  }
  function buildIsZeroAffine() {
    const f = module.addFunction(prefix + "_isZeroAffine");
    f.addParam("p1", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    f.addCode(
      c.i32_and(
        c.call(
          prefixField + "_isZero",
          c.getLocal("p1")
        ),
        c.call(
          prefixField + "_isZero",
          c.i32_add(
            c.getLocal("p1"),
            c.i32_const(n8)
          )
        )
      )
    );
  }
  function buildCopy() {
    const f = module.addFunction(prefix + "_copy");
    f.addParam("ps", "i32");
    f.addParam("pd", "i32");
    const c = f.getCodeBuilder();
    for (let i = 0; i < n64 * 3; i++) {
      f.addCode(
        c.i64_store(
          c.getLocal("pd"),
          i * 8,
          c.i64_load(
            c.getLocal("ps"),
            i * 8
          )
        )
      );
    }
  }
  function buildCopyAffine() {
    const f = module.addFunction(prefix + "_copyAffine");
    f.addParam("ps", "i32");
    f.addParam("pd", "i32");
    const c = f.getCodeBuilder();
    for (let i = 0; i < n64 * 2; i++) {
      f.addCode(
        c.i64_store(
          c.getLocal("pd"),
          i * 8,
          c.i64_load(
            c.getLocal("ps"),
            i * 8
          )
        )
      );
    }
  }
  function buildZero() {
    const f = module.addFunction(prefix + "_zero");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    f.addCode(c.call(
      prefixField + "_zero",
      c.getLocal("pr")
    ));
    f.addCode(c.call(
      prefixField + "_one",
      c.i32_add(
        c.getLocal("pr"),
        c.i32_const(n8)
      )
    ));
    f.addCode(c.call(
      prefixField + "_zero",
      c.i32_add(
        c.getLocal("pr"),
        c.i32_const(n8 * 2)
      )
    ));
  }
  function buildZeroAffine() {
    const f = module.addFunction(prefix + "_zeroAffine");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    f.addCode(c.call(
      prefixField + "_zero",
      c.getLocal("pr")
    ));
    f.addCode(c.call(
      prefixField + "_zero",
      c.i32_add(
        c.getLocal("pr"),
        c.i32_const(n8)
      )
    ));
  }
  function buildEq() {
    const f = module.addFunction(prefix + "_eq");
    f.addParam("p1", "i32");
    f.addParam("p2", "i32");
    f.setReturnType("i32");
    f.addLocal("z1", "i32");
    f.addLocal("z2", "i32");
    const c = f.getCodeBuilder();
    const x1 = c.getLocal("p1");
    const y1 = c.i32_add(c.getLocal("p1"), c.i32_const(n8));
    f.addCode(c.setLocal("z1", c.i32_add(c.getLocal("p1"), c.i32_const(n8 * 2))));
    const z1 = c.getLocal("z1");
    const x2 = c.getLocal("p2");
    const y2 = c.i32_add(c.getLocal("p2"), c.i32_const(n8));
    f.addCode(c.setLocal("z2", c.i32_add(c.getLocal("p2"), c.i32_const(n8 * 2))));
    const z2 = c.getLocal("z2");
    const Z1Z1 = c.i32_const(module.alloc(n8));
    const Z2Z2 = c.i32_const(module.alloc(n8));
    const U1 = c.i32_const(module.alloc(n8));
    const U2 = c.i32_const(module.alloc(n8));
    const Z1_cubed = c.i32_const(module.alloc(n8));
    const Z2_cubed = c.i32_const(module.alloc(n8));
    const S1 = c.i32_const(module.alloc(n8));
    const S2 = c.i32_const(module.alloc(n8));
    f.addCode(
      c.if(
        c.call(prefix + "_isZero", c.getLocal("p1")),
        c.ret(c.call(prefix + "_isZero", c.getLocal("p2")))
      ),
      c.if(
        c.call(prefix + "_isZero", c.getLocal("p2")),
        c.ret(c.i32_const(0))
      ),
      c.if(
        c.call(prefixField + "_isOne", z1),
        c.ret(c.call(prefix + "_eqMixed", c.getLocal("p2"), c.getLocal("p1")))
      ),
      c.if(
        c.call(prefixField + "_isOne", z2),
        c.ret(c.call(prefix + "_eqMixed", c.getLocal("p1"), c.getLocal("p2")))
      ),
      c.call(prefixField + "_square", z1, Z1Z1),
      c.call(prefixField + "_square", z2, Z2Z2),
      c.call(prefixField + "_mul", x1, Z2Z2, U1),
      c.call(prefixField + "_mul", x2, Z1Z1, U2),
      c.call(prefixField + "_mul", z1, Z1Z1, Z1_cubed),
      c.call(prefixField + "_mul", z2, Z2Z2, Z2_cubed),
      c.call(prefixField + "_mul", y1, Z2_cubed, S1),
      c.call(prefixField + "_mul", y2, Z1_cubed, S2),
      c.if(
        c.call(prefixField + "_eq", U1, U2),
        c.if(
          c.call(prefixField + "_eq", S1, S2),
          c.ret(c.i32_const(1))
        )
      ),
      c.ret(c.i32_const(0))
    );
  }
  function buildEqMixed() {
    const f = module.addFunction(prefix + "_eqMixed");
    f.addParam("p1", "i32");
    f.addParam("p2", "i32");
    f.setReturnType("i32");
    f.addLocal("z1", "i32");
    const c = f.getCodeBuilder();
    const x1 = c.getLocal("p1");
    const y1 = c.i32_add(c.getLocal("p1"), c.i32_const(n8));
    f.addCode(c.setLocal("z1", c.i32_add(c.getLocal("p1"), c.i32_const(n8 * 2))));
    const z1 = c.getLocal("z1");
    const x2 = c.getLocal("p2");
    const y2 = c.i32_add(c.getLocal("p2"), c.i32_const(n8));
    const Z1Z1 = c.i32_const(module.alloc(n8));
    const U2 = c.i32_const(module.alloc(n8));
    const Z1_cubed = c.i32_const(module.alloc(n8));
    const S2 = c.i32_const(module.alloc(n8));
    f.addCode(
      c.if(
        c.call(prefix + "_isZero", c.getLocal("p1")),
        c.ret(c.call(prefix + "_isZeroAffine", c.getLocal("p2")))
      ),
      c.if(
        c.call(prefix + "_isZeroAffine", c.getLocal("p2")),
        c.ret(c.i32_const(0))
      ),
      c.if(
        c.call(prefixField + "_isOne", z1),
        c.ret(c.call(prefix + "_eqAffine", c.getLocal("p1"), c.getLocal("p2")))
      ),
      c.call(prefixField + "_square", z1, Z1Z1),
      c.call(prefixField + "_mul", x2, Z1Z1, U2),
      c.call(prefixField + "_mul", z1, Z1Z1, Z1_cubed),
      c.call(prefixField + "_mul", y2, Z1_cubed, S2),
      c.if(
        c.call(prefixField + "_eq", x1, U2),
        c.if(
          c.call(prefixField + "_eq", y1, S2),
          c.ret(c.i32_const(1))
        )
      ),
      c.ret(c.i32_const(0))
    );
  }
  function buildDouble() {
    const f = module.addFunction(prefix + "_double");
    f.addParam("p1", "i32");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    const x = c.getLocal("p1");
    const y = c.i32_add(c.getLocal("p1"), c.i32_const(n8));
    const z = c.i32_add(c.getLocal("p1"), c.i32_const(n8 * 2));
    const x3 = c.getLocal("pr");
    const y3 = c.i32_add(c.getLocal("pr"), c.i32_const(n8));
    const z3 = c.i32_add(c.getLocal("pr"), c.i32_const(n8 * 2));
    const A = c.i32_const(module.alloc(n8));
    const B = c.i32_const(module.alloc(n8));
    const C = c.i32_const(module.alloc(n8));
    const D = c.i32_const(module.alloc(n8));
    const E = c.i32_const(module.alloc(n8));
    const F = c.i32_const(module.alloc(n8));
    const G = c.i32_const(module.alloc(n8));
    const eightC = c.i32_const(module.alloc(n8));
    f.addCode(
      c.if(
        c.call(prefix + "_isZero", c.getLocal("p1")),
        [
          ...c.call(prefix + "_copy", c.getLocal("p1"), c.getLocal("pr")),
          ...c.ret([])
        ]
      ),
      c.if(
        c.call(prefixField + "_isOne", z),
        [
          ...c.ret(c.call(prefix + "_doubleAffine", c.getLocal("p1"), c.getLocal("pr"))),
          ...c.ret([])
        ]
      ),
      c.call(prefixField + "_square", x, A),
      c.call(prefixField + "_square", y, B),
      c.call(prefixField + "_square", B, C),
      c.call(prefixField + "_add", x, B, D),
      c.call(prefixField + "_square", D, D),
      c.call(prefixField + "_sub", D, A, D),
      c.call(prefixField + "_sub", D, C, D),
      c.call(prefixField + "_add", D, D, D),
      c.call(prefixField + "_add", A, A, E),
      c.call(prefixField + "_add", E, A, E),
      c.call(prefixField + "_square", E, F),
      c.call(prefixField + "_mul", y, z, G),
      c.call(prefixField + "_add", D, D, x3),
      c.call(prefixField + "_sub", F, x3, x3),
      c.call(prefixField + "_add", C, C, eightC),
      c.call(prefixField + "_add", eightC, eightC, eightC),
      c.call(prefixField + "_add", eightC, eightC, eightC),
      c.call(prefixField + "_sub", D, x3, y3),
      c.call(prefixField + "_mul", y3, E, y3),
      c.call(prefixField + "_sub", y3, eightC, y3),
      c.call(prefixField + "_add", G, G, z3)
    );
  }
  function buildDoubleAffine() {
    const f = module.addFunction(prefix + "_doubleAffine");
    f.addParam("p1", "i32");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    const x = c.getLocal("p1");
    const y = c.i32_add(c.getLocal("p1"), c.i32_const(n8));
    const x3 = c.getLocal("pr");
    const y3 = c.i32_add(c.getLocal("pr"), c.i32_const(n8));
    const z3 = c.i32_add(c.getLocal("pr"), c.i32_const(n8 * 2));
    const XX = c.i32_const(module.alloc(n8));
    const YY = c.i32_const(module.alloc(n8));
    const YYYY = c.i32_const(module.alloc(n8));
    const S = c.i32_const(module.alloc(n8));
    const M = c.i32_const(module.alloc(n8));
    const eightYYYY = c.i32_const(module.alloc(n8));
    f.addCode(
      c.if(
        c.call(prefix + "_isZeroAffine", c.getLocal("p1")),
        [
          ...c.call(prefix + "_toJacobian", c.getLocal("p1"), c.getLocal("pr")),
          ...c.ret([])
        ]
      ),
      // XX = X1^2
      c.call(prefixField + "_square", x, XX),
      // YY = Y1^2
      c.call(prefixField + "_square", y, YY),
      // YYYY = YY^2
      c.call(prefixField + "_square", YY, YYYY),
      // S = 2*((X1+YY)^2-XX-YYYY)
      c.call(prefixField + "_add", x, YY, S),
      c.call(prefixField + "_square", S, S),
      c.call(prefixField + "_sub", S, XX, S),
      c.call(prefixField + "_sub", S, YYYY, S),
      c.call(prefixField + "_add", S, S, S),
      // M = 3*XX+a  (Hera a=0)
      c.call(prefixField + "_add", XX, XX, M),
      c.call(prefixField + "_add", M, XX, M),
      // Z3 = 2*Y1
      c.call(prefixField + "_add", y, y, z3),
      // T = M^2-2*S
      // X3 = T
      c.call(prefixField + "_square", M, x3),
      c.call(prefixField + "_sub", x3, S, x3),
      c.call(prefixField + "_sub", x3, S, x3),
      // Y3 = M*(S-T)-8*YYYY
      c.call(prefixField + "_add", YYYY, YYYY, eightYYYY),
      c.call(prefixField + "_add", eightYYYY, eightYYYY, eightYYYY),
      c.call(prefixField + "_add", eightYYYY, eightYYYY, eightYYYY),
      c.call(prefixField + "_sub", S, x3, y3),
      c.call(prefixField + "_mul", y3, M, y3),
      c.call(prefixField + "_sub", y3, eightYYYY, y3)
    );
  }
  function buildEqAffine() {
    const f = module.addFunction(prefix + "_eqAffine");
    f.addParam("p1", "i32");
    f.addParam("p2", "i32");
    f.setReturnType("i32");
    f.addLocal("z1", "i32");
    const c = f.getCodeBuilder();
    f.addCode(
      c.ret(c.i32_and(
        c.call(
          prefixField + "_eq",
          c.getLocal("p1"),
          c.getLocal("p2")
        ),
        c.call(
          prefixField + "_eq",
          c.i32_add(c.getLocal("p1"), c.i32_const(n8)),
          c.i32_add(c.getLocal("p2"), c.i32_const(n8))
        )
      ))
    );
  }
  function buildToMontgomery() {
    const f = module.addFunction(prefix + "_toMontgomery");
    f.addParam("p1", "i32");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    f.addCode(c.call(
      prefixField + "_toMontgomery",
      c.getLocal("p1"),
      c.getLocal("pr")
    ));
    for (let i = 1; i < 3; i++) {
      f.addCode(c.call(
        prefixField + "_toMontgomery",
        c.i32_add(c.getLocal("p1"), c.i32_const(i * n8)),
        c.i32_add(c.getLocal("pr"), c.i32_const(i * n8))
      ));
    }
  }
  function buildToMontgomeryAffine() {
    const f = module.addFunction(prefix + "_toMontgomeryAffine");
    f.addParam("p1", "i32");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    f.addCode(c.call(
      prefixField + "_toMontgomery",
      c.getLocal("p1"),
      c.getLocal("pr")
    ));
    for (let i = 1; i < 2; i++) {
      f.addCode(c.call(
        prefixField + "_toMontgomery",
        c.i32_add(c.getLocal("p1"), c.i32_const(i * n8)),
        c.i32_add(c.getLocal("pr"), c.i32_const(i * n8))
      ));
    }
  }
  function buildFromMontgomery() {
    const f = module.addFunction(prefix + "_fromMontgomery");
    f.addParam("p1", "i32");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    f.addCode(c.call(
      prefixField + "_fromMontgomery",
      c.getLocal("p1"),
      c.getLocal("pr")
    ));
    for (let i = 1; i < 3; i++) {
      f.addCode(c.call(
        prefixField + "_fromMontgomery",
        c.i32_add(c.getLocal("p1"), c.i32_const(i * n8)),
        c.i32_add(c.getLocal("pr"), c.i32_const(i * n8))
      ));
    }
  }
  function buildFromMontgomeryAffine() {
    const f = module.addFunction(prefix + "_fromMontgomeryAffine");
    f.addParam("p1", "i32");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    f.addCode(c.call(
      prefixField + "_fromMontgomery",
      c.getLocal("p1"),
      c.getLocal("pr")
    ));
    for (let i = 1; i < 2; i++) {
      f.addCode(c.call(
        prefixField + "_fromMontgomery",
        c.i32_add(c.getLocal("p1"), c.i32_const(i * n8)),
        c.i32_add(c.getLocal("pr"), c.i32_const(i * n8))
      ));
    }
  }
  function buildAdd() {
    const f = module.addFunction(prefix + "_add");
    f.addParam("p1", "i32");
    f.addParam("p2", "i32");
    f.addParam("pr", "i32");
    f.addLocal("z1", "i32");
    f.addLocal("z2", "i32");
    const c = f.getCodeBuilder();
    const x1 = c.getLocal("p1");
    const y1 = c.i32_add(c.getLocal("p1"), c.i32_const(n8));
    f.addCode(c.setLocal("z1", c.i32_add(c.getLocal("p1"), c.i32_const(n8 * 2))));
    const z1 = c.getLocal("z1");
    const x2 = c.getLocal("p2");
    const y2 = c.i32_add(c.getLocal("p2"), c.i32_const(n8));
    f.addCode(c.setLocal("z2", c.i32_add(c.getLocal("p2"), c.i32_const(n8 * 2))));
    const z2 = c.getLocal("z2");
    const x3 = c.getLocal("pr");
    const y3 = c.i32_add(c.getLocal("pr"), c.i32_const(n8));
    const z3 = c.i32_add(c.getLocal("pr"), c.i32_const(n8 * 2));
    const Z1Z1 = c.i32_const(module.alloc(n8));
    const Z2Z2 = c.i32_const(module.alloc(n8));
    const U1 = c.i32_const(module.alloc(n8));
    const U2 = c.i32_const(module.alloc(n8));
    const Z1_cubed = c.i32_const(module.alloc(n8));
    const Z2_cubed = c.i32_const(module.alloc(n8));
    const S1 = c.i32_const(module.alloc(n8));
    const S2 = c.i32_const(module.alloc(n8));
    const H = c.i32_const(module.alloc(n8));
    const S2_minus_S1 = c.i32_const(module.alloc(n8));
    const I = c.i32_const(module.alloc(n8));
    const J = c.i32_const(module.alloc(n8));
    const r = c.i32_const(module.alloc(n8));
    const r2 = c.i32_const(module.alloc(n8));
    const V = c.i32_const(module.alloc(n8));
    const V2 = c.i32_const(module.alloc(n8));
    const S1_J2 = c.i32_const(module.alloc(n8));
    f.addCode(
      c.if(
        c.call(prefix + "_isZero", c.getLocal("p1")),
        [
          ...c.call(prefix + "_copy", c.getLocal("p2"), c.getLocal("pr")),
          ...c.ret([])
        ]
      ),
      c.if(
        c.call(prefix + "_isZero", c.getLocal("p2")),
        [
          ...c.call(prefix + "_copy", c.getLocal("p1"), c.getLocal("pr")),
          ...c.ret([])
        ]
      ),
      c.if(
        c.call(prefixField + "_isOne", z1),
        [
          ...c.call(prefix + "_addMixed", x2, x1, x3),
          ...c.ret([])
        ]
      ),
      c.if(
        c.call(prefixField + "_isOne", z2),
        [
          ...c.call(prefix + "_addMixed", x1, x2, x3),
          ...c.ret([])
        ]
      ),
      c.call(prefixField + "_square", z1, Z1Z1),
      c.call(prefixField + "_square", z2, Z2Z2),
      c.call(prefixField + "_mul", x1, Z2Z2, U1),
      c.call(prefixField + "_mul", x2, Z1Z1, U2),
      c.call(prefixField + "_mul", z1, Z1Z1, Z1_cubed),
      c.call(prefixField + "_mul", z2, Z2Z2, Z2_cubed),
      c.call(prefixField + "_mul", y1, Z2_cubed, S1),
      c.call(prefixField + "_mul", y2, Z1_cubed, S2),
      c.if(
        c.call(prefixField + "_eq", U1, U2),
        c.if(
          c.call(prefixField + "_eq", S1, S2),
          [
            ...c.call(prefix + "_double", c.getLocal("p1"), c.getLocal("pr")),
            ...c.ret([])
          ]
        )
      ),
      c.call(prefixField + "_sub", U2, U1, H),
      c.call(prefixField + "_sub", S2, S1, S2_minus_S1),
      c.call(prefixField + "_add", H, H, I),
      c.call(prefixField + "_square", I, I),
      c.call(prefixField + "_mul", H, I, J),
      c.call(prefixField + "_add", S2_minus_S1, S2_minus_S1, r),
      c.call(prefixField + "_mul", U1, I, V),
      c.call(prefixField + "_square", r, r2),
      c.call(prefixField + "_add", V, V, V2),
      c.call(prefixField + "_sub", r2, J, x3),
      c.call(prefixField + "_sub", x3, V2, x3),
      c.call(prefixField + "_mul", S1, J, S1_J2),
      c.call(prefixField + "_add", S1_J2, S1_J2, S1_J2),
      c.call(prefixField + "_sub", V, x3, y3),
      c.call(prefixField + "_mul", y3, r, y3),
      c.call(prefixField + "_sub", y3, S1_J2, y3),
      c.call(prefixField + "_add", z1, z2, z3),
      c.call(prefixField + "_square", z3, z3),
      c.call(prefixField + "_sub", z3, Z1Z1, z3),
      c.call(prefixField + "_sub", z3, Z2Z2, z3),
      c.call(prefixField + "_mul", z3, H, z3)
    );
  }
  function buildAddMixed() {
    const f = module.addFunction(prefix + "_addMixed");
    f.addParam("p1", "i32");
    f.addParam("p2", "i32");
    f.addParam("pr", "i32");
    f.addLocal("z1", "i32");
    const c = f.getCodeBuilder();
    const x1 = c.getLocal("p1");
    const y1 = c.i32_add(c.getLocal("p1"), c.i32_const(n8));
    f.addCode(c.setLocal("z1", c.i32_add(c.getLocal("p1"), c.i32_const(n8 * 2))));
    const z1 = c.getLocal("z1");
    const x2 = c.getLocal("p2");
    const y2 = c.i32_add(c.getLocal("p2"), c.i32_const(n8));
    const x3 = c.getLocal("pr");
    const y3 = c.i32_add(c.getLocal("pr"), c.i32_const(n8));
    const z3 = c.i32_add(c.getLocal("pr"), c.i32_const(n8 * 2));
    const Z1Z1 = c.i32_const(module.alloc(n8));
    const U2 = c.i32_const(module.alloc(n8));
    const Z1_cubed = c.i32_const(module.alloc(n8));
    const S2 = c.i32_const(module.alloc(n8));
    const H = c.i32_const(module.alloc(n8));
    const HH = c.i32_const(module.alloc(n8));
    const S2_minus_y1 = c.i32_const(module.alloc(n8));
    const I = c.i32_const(module.alloc(n8));
    const J = c.i32_const(module.alloc(n8));
    const r = c.i32_const(module.alloc(n8));
    const r2 = c.i32_const(module.alloc(n8));
    const V = c.i32_const(module.alloc(n8));
    const V2 = c.i32_const(module.alloc(n8));
    const y1_J2 = c.i32_const(module.alloc(n8));
    f.addCode(
      c.if(
        c.call(prefix + "_isZero", c.getLocal("p1")),
        [
          ...c.call(prefix + "_copyAffine", c.getLocal("p2"), c.getLocal("pr")),
          ...c.call(prefixField + "_one", c.i32_add(c.getLocal("pr"), c.i32_const(n8 * 2))),
          ...c.ret([])
        ]
      ),
      c.if(
        c.call(prefix + "_isZeroAffine", c.getLocal("p2")),
        [
          ...c.call(prefix + "_copy", c.getLocal("p1"), c.getLocal("pr")),
          ...c.ret([])
        ]
      ),
      c.if(
        c.call(prefixField + "_isOne", z1),
        [
          ...c.call(prefix + "_addAffine", x1, x2, x3),
          ...c.ret([])
        ]
      ),
      c.call(prefixField + "_square", z1, Z1Z1),
      c.call(prefixField + "_mul", x2, Z1Z1, U2),
      c.call(prefixField + "_mul", z1, Z1Z1, Z1_cubed),
      c.call(prefixField + "_mul", y2, Z1_cubed, S2),
      c.if(
        c.call(prefixField + "_eq", x1, U2),
        c.if(
          c.call(prefixField + "_eq", y1, S2),
          [
            ...c.call(prefix + "_doubleAffine", c.getLocal("p2"), c.getLocal("pr")),
            ...c.ret([])
          ]
        )
      ),
      c.call(prefixField + "_sub", U2, x1, H),
      c.call(prefixField + "_sub", S2, y1, S2_minus_y1),
      c.call(prefixField + "_square", H, HH),
      c.call(prefixField + "_add", HH, HH, I),
      c.call(prefixField + "_add", I, I, I),
      c.call(prefixField + "_mul", H, I, J),
      c.call(prefixField + "_add", S2_minus_y1, S2_minus_y1, r),
      c.call(prefixField + "_mul", x1, I, V),
      c.call(prefixField + "_square", r, r2),
      c.call(prefixField + "_add", V, V, V2),
      c.call(prefixField + "_sub", r2, J, x3),
      c.call(prefixField + "_sub", x3, V2, x3),
      c.call(prefixField + "_mul", y1, J, y1_J2),
      c.call(prefixField + "_add", y1_J2, y1_J2, y1_J2),
      c.call(prefixField + "_sub", V, x3, y3),
      c.call(prefixField + "_mul", y3, r, y3),
      c.call(prefixField + "_sub", y3, y1_J2, y3),
      c.call(prefixField + "_add", z1, H, z3),
      c.call(prefixField + "_square", z3, z3),
      c.call(prefixField + "_sub", z3, Z1Z1, z3),
      c.call(prefixField + "_sub", z3, HH, z3)
    );
  }
  function buildAddAffine() {
    const f = module.addFunction(prefix + "_addAffine");
    f.addParam("p1", "i32");
    f.addParam("p2", "i32");
    f.addParam("pr", "i32");
    f.addLocal("z1", "i32");
    const c = f.getCodeBuilder();
    const x1 = c.getLocal("p1");
    const y1 = c.i32_add(c.getLocal("p1"), c.i32_const(n8));
    f.addCode(c.setLocal("z1", c.i32_add(c.getLocal("p1"), c.i32_const(n8 * 2))));
    const x2 = c.getLocal("p2");
    const y2 = c.i32_add(c.getLocal("p2"), c.i32_const(n8));
    const x3 = c.getLocal("pr");
    const y3 = c.i32_add(c.getLocal("pr"), c.i32_const(n8));
    const z3 = c.i32_add(c.getLocal("pr"), c.i32_const(n8 * 2));
    const H = c.i32_const(module.alloc(n8));
    const HH = c.i32_const(module.alloc(n8));
    const y2_minus_y1 = c.i32_const(module.alloc(n8));
    const I = c.i32_const(module.alloc(n8));
    const J = c.i32_const(module.alloc(n8));
    const r = c.i32_const(module.alloc(n8));
    const r2 = c.i32_const(module.alloc(n8));
    const V = c.i32_const(module.alloc(n8));
    const V2 = c.i32_const(module.alloc(n8));
    const y1_J2 = c.i32_const(module.alloc(n8));
    f.addCode(
      c.if(
        c.call(prefix + "_isZeroAffine", c.getLocal("p1")),
        [
          ...c.call(prefix + "_copyAffine", c.getLocal("p2"), c.getLocal("pr")),
          ...c.call(prefixField + "_one", c.i32_add(c.getLocal("pr"), c.i32_const(n8 * 2))),
          ...c.ret([])
        ]
      ),
      c.if(
        c.call(prefix + "_isZeroAffine", c.getLocal("p2")),
        [
          ...c.call(prefix + "_copyAffine", c.getLocal("p1"), c.getLocal("pr")),
          ...c.call(prefixField + "_one", c.i32_add(c.getLocal("pr"), c.i32_const(n8 * 2))),
          ...c.ret([])
        ]
      ),
      c.if(
        c.call(prefixField + "_eq", x1, x2),
        c.if(
          c.call(prefixField + "_eq", y1, y2),
          [
            ...c.call(prefix + "_doubleAffine", c.getLocal("p2"), c.getLocal("pr")),
            ...c.ret([])
          ]
        )
      ),
      c.call(prefixField + "_sub", x2, x1, H),
      c.call(prefixField + "_sub", y2, y1, y2_minus_y1),
      c.call(prefixField + "_square", H, HH),
      c.call(prefixField + "_add", HH, HH, I),
      c.call(prefixField + "_add", I, I, I),
      c.call(prefixField + "_mul", H, I, J),
      c.call(prefixField + "_add", y2_minus_y1, y2_minus_y1, r),
      c.call(prefixField + "_mul", x1, I, V),
      c.call(prefixField + "_square", r, r2),
      c.call(prefixField + "_add", V, V, V2),
      c.call(prefixField + "_sub", r2, J, x3),
      c.call(prefixField + "_sub", x3, V2, x3),
      c.call(prefixField + "_mul", y1, J, y1_J2),
      c.call(prefixField + "_add", y1_J2, y1_J2, y1_J2),
      c.call(prefixField + "_sub", V, x3, y3),
      c.call(prefixField + "_mul", y3, r, y3),
      c.call(prefixField + "_sub", y3, y1_J2, y3),
      c.call(prefixField + "_add", H, H, z3)
    );
  }
  function buildNeg() {
    const f = module.addFunction(prefix + "_neg");
    f.addParam("p1", "i32");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    const x = c.getLocal("p1");
    const y = c.i32_add(c.getLocal("p1"), c.i32_const(n8));
    const z = c.i32_add(c.getLocal("p1"), c.i32_const(n8 * 2));
    const x3 = c.getLocal("pr");
    const y3 = c.i32_add(c.getLocal("pr"), c.i32_const(n8));
    const z3 = c.i32_add(c.getLocal("pr"), c.i32_const(n8 * 2));
    f.addCode(
      c.call(prefixField + "_copy", x, x3),
      c.call(prefixField + "_neg", y, y3),
      c.call(prefixField + "_copy", z, z3)
    );
  }
  function buildNegAffine() {
    const f = module.addFunction(prefix + "_negAffine");
    f.addParam("p1", "i32");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    const x = c.getLocal("p1");
    const y = c.i32_add(c.getLocal("p1"), c.i32_const(n8));
    const x3 = c.getLocal("pr");
    const y3 = c.i32_add(c.getLocal("pr"), c.i32_const(n8));
    f.addCode(
      c.call(prefixField + "_copy", x, x3),
      c.call(prefixField + "_neg", y, y3)
    );
  }
  function buildSub() {
    const f = module.addFunction(prefix + "_sub");
    f.addParam("p1", "i32");
    f.addParam("p2", "i32");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    const AUX = c.i32_const(module.alloc(n8 * 3));
    f.addCode(
      c.call(prefix + "_neg", c.getLocal("p2"), AUX),
      c.call(prefix + "_add", c.getLocal("p1"), AUX, c.getLocal("pr"))
    );
  }
  function buildSubMixed() {
    const f = module.addFunction(prefix + "_subMixed");
    f.addParam("p1", "i32");
    f.addParam("p2", "i32");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    const AUX = c.i32_const(module.alloc(n8 * 3));
    f.addCode(
      c.call(prefix + "_negAffine", c.getLocal("p2"), AUX),
      c.call(prefix + "_addMixed", c.getLocal("p1"), AUX, c.getLocal("pr"))
    );
  }
  function buildSubAffine() {
    const f = module.addFunction(prefix + "_subAffine");
    f.addParam("p1", "i32");
    f.addParam("p2", "i32");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    const AUX = c.i32_const(module.alloc(n8 * 3));
    f.addCode(
      c.call(prefix + "_negAffine", c.getLocal("p2"), AUX),
      c.call(prefix + "_addAffine", c.getLocal("p1"), AUX, c.getLocal("pr"))
    );
  }
  function buildNormalize() {
    const f = module.addFunction(prefix + "_normalize");
    f.addParam("p1", "i32");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    const x = c.getLocal("p1");
    const y = c.i32_add(c.getLocal("p1"), c.i32_const(n8));
    const z = c.i32_add(c.getLocal("p1"), c.i32_const(n8 * 2));
    const x3 = c.getLocal("pr");
    const y3 = c.i32_add(c.getLocal("pr"), c.i32_const(n8));
    const z3 = c.i32_add(c.getLocal("pr"), c.i32_const(n8 * 2));
    const Z_inv = c.i32_const(module.alloc(n8));
    const Z2_inv = c.i32_const(module.alloc(n8));
    const Z3_inv = c.i32_const(module.alloc(n8));
    f.addCode(
      c.if(
        c.call(prefix + "_isZero", c.getLocal("p1")),
        c.call(prefix + "_zero", c.getLocal("pr")),
        [
          ...c.call(prefixField + "_inverse", z, Z_inv),
          ...c.call(prefixField + "_square", Z_inv, Z2_inv),
          ...c.call(prefixField + "_mul", Z_inv, Z2_inv, Z3_inv),
          ...c.call(prefixField + "_mul", x, Z2_inv, x3),
          ...c.call(prefixField + "_mul", y, Z3_inv, y3),
          ...c.call(prefixField + "_one", z3)
        ]
      )
    );
  }
  function buildToAffine() {
    const f = module.addFunction(prefix + "_toAffine");
    f.addParam("p1", "i32");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    const x = c.getLocal("p1");
    const y = c.i32_add(c.getLocal("p1"), c.i32_const(n8));
    const z = c.i32_add(c.getLocal("p1"), c.i32_const(n8 * 2));
    const x3 = c.getLocal("pr");
    const y3 = c.i32_add(c.getLocal("pr"), c.i32_const(n8));
    const Z_inv = c.i32_const(module.alloc(n8));
    const Z2_inv = c.i32_const(module.alloc(n8));
    const Z3_inv = c.i32_const(module.alloc(n8));
    f.addCode(
      c.if(
        c.call(prefix + "_isZero", c.getLocal("p1")),
        [
          ...c.call(prefixField + "_zero", x3),
          ...c.call(prefixField + "_zero", y3)
        ],
        [
          ...c.call(prefixField + "_inverse", z, Z_inv),
          ...c.call(prefixField + "_square", Z_inv, Z2_inv),
          ...c.call(prefixField + "_mul", Z_inv, Z2_inv, Z3_inv),
          ...c.call(prefixField + "_mul", x, Z2_inv, x3),
          ...c.call(prefixField + "_mul", y, Z3_inv, y3)
        ]
      )
    );
  }
  function buildToJacobian() {
    const f = module.addFunction(prefix + "_toJacobian");
    f.addParam("p1", "i32");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    const x = c.getLocal("p1");
    const y = c.i32_add(c.getLocal("p1"), c.i32_const(n8));
    const x3 = c.getLocal("pr");
    const y3 = c.i32_add(c.getLocal("pr"), c.i32_const(n8));
    const z3 = c.i32_add(c.getLocal("pr"), c.i32_const(n8 * 2));
    f.addCode(
      c.if(
        c.call(prefix + "_isZeroAffine", c.getLocal("p1")),
        c.call(prefix + "_zero", c.getLocal("pr")),
        [
          ...c.call(prefixField + "_one", z3),
          ...c.call(prefixField + "_copy", y, y3),
          ...c.call(prefixField + "_copy", x, x3)
        ]
      )
    );
  }
  function buildBatchToAffine() {
    const f = module.addFunction(prefix + "_batchToAffine");
    f.addParam("pIn", "i32");
    f.addParam("n", "i32");
    f.addParam("pOut", "i32");
    f.addLocal("pAux", "i32");
    f.addLocal("itIn", "i32");
    f.addLocal("itAux", "i32");
    f.addLocal("itOut", "i32");
    f.addLocal("i", "i32");
    const c = f.getCodeBuilder();
    const tmp = c.i32_const(module.alloc(n8));
    f.addCode(
      c.setLocal("pAux", c.i32_load(c.i32_const(0))),
      c.i32_store(
        c.i32_const(0),
        c.i32_add(
          c.getLocal("pAux"),
          c.i32_mul(c.getLocal("n"), c.i32_const(n8))
        )
      ),
      c.call(
        prefixField + "_batchInverse",
        c.i32_add(c.getLocal("pIn"), c.i32_const(n8 * 2)),
        c.i32_const(n8 * 3),
        c.getLocal("n"),
        c.getLocal("pAux"),
        c.i32_const(n8)
      ),
      c.setLocal("itIn", c.getLocal("pIn")),
      c.setLocal("itAux", c.getLocal("pAux")),
      c.setLocal("itOut", c.getLocal("pOut")),
      c.setLocal("i", c.i32_const(0)),
      c.block(c.loop(
        c.br_if(1, c.i32_eq(c.getLocal("i"), c.getLocal("n"))),
        c.if(
          c.call(prefixField + "_isZero", c.getLocal("itAux")),
          [
            ...c.call(prefixField + "_zero", c.getLocal("itOut")),
            ...c.call(prefixField + "_zero", c.i32_add(c.getLocal("itOut"), c.i32_const(n8)))
          ],
          [
            ...c.call(
              prefixField + "_mul",
              c.getLocal("itAux"),
              c.i32_add(c.getLocal("itIn"), c.i32_const(n8)),
              tmp
            ),
            ...c.call(
              prefixField + "_square",
              c.getLocal("itAux"),
              c.getLocal("itAux")
            ),
            ...c.call(
              prefixField + "_mul",
              c.getLocal("itAux"),
              c.getLocal("itIn"),
              c.getLocal("itOut")
            ),
            ...c.call(
              prefixField + "_mul",
              c.getLocal("itAux"),
              tmp,
              c.i32_add(c.getLocal("itOut"), c.i32_const(n8))
            )
          ]
        ),
        c.setLocal("itIn", c.i32_add(c.getLocal("itIn"), c.i32_const(n8 * 3))),
        c.setLocal("itOut", c.i32_add(c.getLocal("itOut"), c.i32_const(n8 * 2))),
        c.setLocal("itAux", c.i32_add(c.getLocal("itAux"), c.i32_const(n8))),
        c.setLocal("i", c.i32_add(c.getLocal("i"), c.i32_const(1))),
        c.br(0)
      )),
      c.i32_store(
        c.i32_const(0),
        c.getLocal("pAux")
      )
    );
  }
  function buildReverseBytes() {
    const f = module.addFunction(prefix + "__reverseBytes");
    f.addParam("pIn", "i32");
    f.addParam("n", "i32");
    f.addParam("pOut", "i32");
    f.addLocal("itOut", "i32");
    f.addLocal("itIn", "i32");
    const c = f.getCodeBuilder();
    f.addCode(
      c.setLocal(
        "itOut",
        c.i32_sub(
          c.i32_add(
            c.getLocal("pOut"),
            c.getLocal("n")
          ),
          c.i32_const(1)
        )
      ),
      c.setLocal(
        "itIn",
        c.getLocal("pIn")
      ),
      c.block(c.loop(
        c.br_if(1, c.i32_lt_s(c.getLocal("itOut"), c.getLocal("pOut"))),
        c.i32_store8(
          c.getLocal("itOut"),
          c.i32_load8_u(c.getLocal("itIn"))
        ),
        c.setLocal("itOut", c.i32_sub(c.getLocal("itOut"), c.i32_const(1))),
        c.setLocal("itIn", c.i32_add(c.getLocal("itIn"), c.i32_const(1))),
        c.br(0)
      ))
    );
  }
  function buildLEMtoC() {
    const f = module.addFunction(prefix + "_LEMtoC");
    f.addParam("pIn", "i32");
    f.addParam("pOut", "i32");
    const c = f.getCodeBuilder();
    const tmp = c.i32_const(module.alloc(n8));
    f.addCode(
      c.if(
        c.call(prefix + "_isZeroAffine", c.getLocal("pIn")),
        [
          ...c.call(prefixField + "_zero", c.getLocal("pOut")),
          ...c.i32_store8(
            c.getLocal("pOut"),
            c.i32_const(64)
          ),
          ...c.ret([])
        ]
      ),
      c.call(prefixField + "_fromMontgomery", c.getLocal("pIn"), tmp),
      c.call(prefix + "__reverseBytes", tmp, c.i32_const(n8), c.getLocal("pOut")),
      c.if(
        c.i32_eq(
          c.call(prefixField + "_sign", c.i32_add(c.getLocal("pIn"), c.i32_const(n8))),
          c.i32_const(-1)
        ),
        c.i32_store8(
          c.getLocal("pOut"),
          c.i32_or(
            c.i32_load8_u(c.getLocal("pOut")),
            c.i32_const(128)
          )
        )
      )
    );
  }
  function buildLEMtoU() {
    const f = module.addFunction(prefix + "_LEMtoU");
    f.addParam("pIn", "i32");
    f.addParam("pOut", "i32");
    const c = f.getCodeBuilder();
    const pTmp = module.alloc(n8 * 2);
    const tmp = c.i32_const(pTmp);
    const tmpX = c.i32_const(pTmp);
    const tmpY = c.i32_const(pTmp + n8);
    f.addCode(
      c.if(
        c.call(prefix + "_isZeroAffine", c.getLocal("pIn")),
        [
          ...c.call(prefix + "_zeroAffine", c.getLocal("pOut")),
          ...c.ret([])
        ]
      ),
      c.call(prefix + "_fromMontgomeryAffine", c.getLocal("pIn"), tmp),
      c.call(prefix + "__reverseBytes", tmpX, c.i32_const(n8), c.getLocal("pOut")),
      c.call(prefix + "__reverseBytes", tmpY, c.i32_const(n8), c.i32_add(c.getLocal("pOut"), c.i32_const(n8)))
    );
  }
  function buildUtoLEM() {
    const f = module.addFunction(prefix + "_UtoLEM");
    f.addParam("pIn", "i32");
    f.addParam("pOut", "i32");
    const c = f.getCodeBuilder();
    const pTmp = module.alloc(n8 * 2);
    const tmp = c.i32_const(pTmp);
    const tmpX = c.i32_const(pTmp);
    const tmpY = c.i32_const(pTmp + n8);
    f.addCode(
      c.if(
        c.i32_and(c.i32_load8_u(c.getLocal("pIn")), c.i32_const(64)),
        [
          ...c.call(prefix + "_zeroAffine", c.getLocal("pOut")),
          ...c.ret([])
        ]
      ),
      c.call(prefix + "__reverseBytes", c.getLocal("pIn"), c.i32_const(n8), tmpX),
      c.call(prefix + "__reverseBytes", c.i32_add(c.getLocal("pIn"), c.i32_const(n8)), c.i32_const(n8), tmpY),
      c.call(prefix + "_toMontgomeryAffine", tmp, c.getLocal("pOut"))
    );
  }
  function buildCtoLEM() {
    const f = module.addFunction(prefix + "_CtoLEM");
    f.addParam("pIn", "i32");
    f.addParam("pOut", "i32");
    f.addLocal("firstByte", "i32");
    f.addLocal("greatest", "i32");
    const c = f.getCodeBuilder();
    const pTmp = module.alloc(n8 * 2);
    const tmpX = c.i32_const(pTmp);
    const tmpY = c.i32_const(pTmp + n8);
    f.addCode(
      c.setLocal("firstByte", c.i32_load8_u(c.getLocal("pIn"))),
      c.if(
        c.i32_and(
          c.getLocal("firstByte"),
          c.i32_const(64)
        ),
        [
          ...c.call(prefix + "_zeroAffine", c.getLocal("pOut")),
          ...c.ret([])
        ]
      ),
      c.setLocal(
        "greatest",
        c.i32_and(
          c.getLocal("firstByte"),
          c.i32_const(128)
        )
      ),
      c.call(prefixField + "_copy", c.getLocal("pIn"), tmpY),
      c.i32_store8(tmpY, c.i32_and(c.getLocal("firstByte"), c.i32_const(63))),
      c.call(prefix + "__reverseBytes", tmpY, c.i32_const(n8), tmpX),
      c.call(prefixField + "_toMontgomery", tmpX, c.getLocal("pOut")),
      c.call(prefixField + "_square", c.getLocal("pOut"), tmpY),
      c.call(prefixField + "_mul", c.getLocal("pOut"), tmpY, tmpY),
      c.call(prefixField + "_add", tmpY, c.i32_const(pB), tmpY),
      c.call(prefixField + "_sqrt", tmpY, tmpY),
      c.call(prefixField + "_neg", tmpY, tmpX),
      c.if(
        c.i32_eq(
          c.call(prefixField + "_sign", tmpY),
          c.i32_const(-1)
        ),
        c.if(
          c.getLocal("greatest"),
          c.call(prefixField + "_copy", tmpY, c.i32_add(c.getLocal("pOut"), c.i32_const(n8))),
          c.call(prefixField + "_neg", tmpY, c.i32_add(c.getLocal("pOut"), c.i32_const(n8)))
        ),
        c.if(
          c.getLocal("greatest"),
          c.call(prefixField + "_neg", tmpY, c.i32_add(c.getLocal("pOut"), c.i32_const(n8))),
          c.call(prefixField + "_copy", tmpY, c.i32_add(c.getLocal("pOut"), c.i32_const(n8)))
        )
      )
    );
  }
  function buildInCurveAffine() {
    const f = module.addFunction(prefix + "_inCurveAffine");
    f.addParam("pIn", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    const x = c.getLocal("pIn");
    const y = c.i32_add(c.getLocal("pIn"), c.i32_const(n8));
    const y2 = c.i32_const(module.alloc(n8));
    const x3b = c.i32_const(module.alloc(n8));
    f.addCode(
      c.call(prefixField + "_square", y, y2),
      c.call(prefixField + "_square", x, x3b),
      c.call(prefixField + "_mul", x, x3b, x3b),
      c.call(prefixField + "_add", x3b, c.i32_const(pB), x3b),
      c.ret(
        c.call(prefixField + "_eq", y2, x3b)
      )
    );
  }
  function buildInCurve() {
    const f = module.addFunction(prefix + "_inCurve");
    f.addParam("pIn", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    const aux = c.i32_const(module.alloc(n8 * 2));
    f.addCode(
      c.call(prefix + "_toAffine", c.getLocal("pIn"), aux),
      c.ret(
        c.call(prefix + "_inCurveAffine", aux)
      )
    );
  }
  buildIsZeroAffine();
  buildIsZero();
  buildZeroAffine();
  buildZero();
  buildCopyAffine();
  buildCopy();
  buildToJacobian();
  buildEqAffine();
  buildEqMixed();
  buildEq();
  buildDoubleAffine();
  buildDouble();
  buildAddAffine();
  buildAddMixed();
  buildAdd();
  buildNegAffine();
  buildNeg();
  buildSubAffine();
  buildSubMixed();
  buildSub();
  buildFromMontgomeryAffine();
  buildFromMontgomery();
  buildToMontgomeryAffine();
  buildToMontgomery();
  buildToAffine();
  buildInCurveAffine();
  buildInCurve();
  buildBatchToAffine();
  buildNormalize();
  buildReverseBytes();
  buildLEMtoU();
  buildLEMtoC();
  buildUtoLEM();
  buildCtoLEM();
  buildBatchConvertion(module, prefix + "_batchLEMtoU", prefix + "_LEMtoU", n8 * 2, n8 * 2);
  buildBatchConvertion(module, prefix + "_batchLEMtoC", prefix + "_LEMtoC", n8 * 2, n8);
  buildBatchConvertion(module, prefix + "_batchUtoLEM", prefix + "_UtoLEM", n8 * 2, n8 * 2);
  buildBatchConvertion(module, prefix + "_batchCtoLEM", prefix + "_CtoLEM", n8, n8 * 2, true);
  buildBatchConvertion(module, prefix + "_batchToJacobian", prefix + "_toJacobian", n8 * 2, n8 * 3, true);
  buildMultiexp$1(module, prefix, prefix + "_multiexp", prefix + "_add", n8 * 3);
  buildMultiexp$1(module, prefix, prefix + "_multiexpAffine", prefix + "_addMixed", n8 * 2);
  buildTimesScalarNAF2(
    module,
    prefix + "_timesScalar",
    n8 * 3,
    prefix + "_add",
    prefix + "_double",
    prefix + "_sub",
    prefix + "_copy",
    prefix + "_zero"
  );
  buildTimesScalarNAF2(
    module,
    prefix + "_timesScalarAffine",
    n8 * 2,
    prefix + "_addMixed",
    prefix + "_double",
    prefix + "_subMixed",
    prefix + "_copyAffine",
    prefix + "_zero"
  );
  module.exportFunction(prefix + "_isZero");
  module.exportFunction(prefix + "_isZeroAffine");
  module.exportFunction(prefix + "_eq");
  module.exportFunction(prefix + "_eqMixed");
  module.exportFunction(prefix + "_eqAffine");
  module.exportFunction(prefix + "_copy");
  module.exportFunction(prefix + "_copyAffine");
  module.exportFunction(prefix + "_zero");
  module.exportFunction(prefix + "_zeroAffine");
  module.exportFunction(prefix + "_double");
  module.exportFunction(prefix + "_doubleAffine");
  module.exportFunction(prefix + "_add");
  module.exportFunction(prefix + "_addMixed");
  module.exportFunction(prefix + "_addAffine");
  module.exportFunction(prefix + "_neg");
  module.exportFunction(prefix + "_negAffine");
  module.exportFunction(prefix + "_sub");
  module.exportFunction(prefix + "_subMixed");
  module.exportFunction(prefix + "_subAffine");
  module.exportFunction(prefix + "_fromMontgomery");
  module.exportFunction(prefix + "_fromMontgomeryAffine");
  module.exportFunction(prefix + "_toMontgomery");
  module.exportFunction(prefix + "_toMontgomeryAffine");
  module.exportFunction(prefix + "_timesScalar");
  module.exportFunction(prefix + "_timesScalarAffine");
  module.exportFunction(prefix + "_normalize");
  module.exportFunction(prefix + "_LEMtoU");
  module.exportFunction(prefix + "_LEMtoC");
  module.exportFunction(prefix + "_UtoLEM");
  module.exportFunction(prefix + "_CtoLEM");
  module.exportFunction(prefix + "_batchLEMtoU");
  module.exportFunction(prefix + "_batchLEMtoC");
  module.exportFunction(prefix + "_batchUtoLEM");
  module.exportFunction(prefix + "_batchCtoLEM");
  module.exportFunction(prefix + "_toAffine");
  module.exportFunction(prefix + "_toJacobian");
  module.exportFunction(prefix + "_batchToAffine");
  module.exportFunction(prefix + "_batchToJacobian");
  module.exportFunction(prefix + "_inCurve");
  module.exportFunction(prefix + "_inCurveAffine");
  return prefix;
};
var { isOdd: isOdd$2, modInv: modInv$1, modPow } = bigint;
var utils$3 = utils$6;
var build_fft = function buildFFT(module, prefix, gPrefix, fPrefix, opGtimesF) {
  const n64f = module.modules[fPrefix].n64;
  const n8f = n64f * 8;
  const n64g = module.modules[gPrefix].n64;
  const n8g = n64g * 8;
  const q = module.modules[fPrefix].q;
  let rem = q - 1n;
  let maxBits = 0;
  while (!isOdd$2(rem)) {
    maxBits++;
    rem = rem >> 1n;
  }
  let nr = 2n;
  while (modPow(nr, q >> 1n, q) === 1n) nr = nr + 1n;
  const w = new Array(maxBits + 1);
  w[maxBits] = modPow(nr, rem, q);
  let n = maxBits - 1;
  while (n >= 0) {
    w[n] = modPow(w[n + 1], 2n, q);
    n--;
  }
  const bytes = [];
  const R = (1n << BigInt(n8f * 8)) % q;
  for (let i = 0; i < w.length; i++) {
    const m = w[i] * R % q;
    bytes.push(...utils$3.bigInt2BytesLE(m, n8f));
  }
  const ROOTs = module.alloc(bytes);
  const i2 = new Array(maxBits + 1);
  i2[0] = 1n;
  for (let i = 1; i <= maxBits; i++) {
    i2[i] = i2[i - 1] * 2n;
  }
  const bytesi2 = [];
  for (let i = 0; i <= maxBits; i++) {
    const m = modInv$1(i2[i], q) * R % q;
    bytesi2.push(...utils$3.bigInt2BytesLE(m, n8f));
  }
  const INV2 = module.alloc(bytesi2);
  const shift = modPow(nr, 2n, q);
  const bytesShiftToSmallM = [];
  const bytesSConst = [];
  for (let i = 0; i <= maxBits; i++) {
    const shiftToSmallM = modPow(shift, 2n ** BigInt(i), q);
    const sConst = modInv$1(q + 1n - shiftToSmallM, q);
    bytesShiftToSmallM.push(...utils$3.bigInt2BytesLE(shiftToSmallM * R % q, n8f));
    bytesSConst.push(...utils$3.bigInt2BytesLE(sConst * R % q, n8f));
  }
  const SHIFT_TO_M = module.alloc(bytesShiftToSmallM);
  const SCONST = module.alloc(bytesSConst);
  function rev(x) {
    let r = 0;
    for (let i = 0; i < 8; i++) {
      if (x & 1 << i) {
        r = r | 128 >> i;
      }
    }
    return r;
  }
  const rtable = Array(256);
  for (let i = 0; i < 256; i++) {
    rtable[i] = rev(i);
  }
  const REVTABLE = module.alloc(rtable);
  function buildLog2() {
    const f = module.addFunction(prefix + "__log2");
    f.addParam("n", "i32");
    f.setReturnType("i32");
    f.addLocal("bits", "i32");
    f.addLocal("aux", "i32");
    const c = f.getCodeBuilder();
    f.addCode(
      c.setLocal(
        "aux",
        c.i32_shr_u(
          c.getLocal("n"),
          c.i32_const(1)
        )
      )
    );
    f.addCode(c.setLocal("bits", c.i32_const(0)));
    f.addCode(c.block(c.loop(
      c.br_if(
        1,
        c.i32_eqz(c.getLocal("aux"))
      ),
      c.setLocal(
        "aux",
        c.i32_shr_u(
          c.getLocal("aux"),
          c.i32_const(1)
        )
      ),
      c.setLocal(
        "bits",
        c.i32_add(
          c.getLocal("bits"),
          c.i32_const(1)
        )
      ),
      c.br(0)
    )));
    f.addCode(c.if(
      c.i32_ne(
        c.getLocal("n"),
        c.i32_shl(
          c.i32_const(1),
          c.getLocal("bits")
        )
      ),
      c.unreachable()
    ));
    f.addCode(c.if(
      c.i32_gt_u(
        c.getLocal("bits"),
        c.i32_const(maxBits)
      ),
      c.unreachable()
    ));
    f.addCode(c.getLocal("bits"));
  }
  function buildFFT3() {
    const f = module.addFunction(prefix + "_fft");
    f.addParam("px", "i32");
    f.addParam("n", "i32");
    f.addLocal("bits", "i32");
    const c = f.getCodeBuilder();
    const One = c.i32_const(module.alloc(n8f));
    f.addCode(
      c.setLocal(
        "bits",
        c.call(
          prefix + "__log2",
          c.getLocal("n")
        )
      ),
      c.call(fPrefix + "_one", One),
      c.call(
        prefix + "_rawfft",
        c.getLocal("px"),
        c.getLocal("bits"),
        c.i32_const(0),
        One
      )
    );
  }
  function buildIFFT() {
    const f = module.addFunction(prefix + "_ifft");
    f.addParam("px", "i32");
    f.addParam("n", "i32");
    f.addLocal("bits", "i32");
    f.addLocal("pInv2", "i32");
    const c = f.getCodeBuilder();
    f.addCode(
      c.setLocal(
        "bits",
        c.call(
          prefix + "__log2",
          c.getLocal("n")
        )
      ),
      c.setLocal(
        "pInv2",
        c.i32_add(
          c.i32_const(INV2),
          c.i32_mul(
            c.getLocal("bits"),
            c.i32_const(n8f)
          )
        )
      ),
      c.call(
        prefix + "_rawfft",
        c.getLocal("px"),
        c.getLocal("bits"),
        c.i32_const(1),
        c.getLocal("pInv2")
      )
    );
  }
  function buildRawFFT() {
    const f = module.addFunction(prefix + "_rawfft");
    f.addParam("px", "i32");
    f.addParam("bits", "i32");
    f.addParam("reverse", "i32");
    f.addParam("mulFactor", "i32");
    f.addLocal("s", "i32");
    f.addLocal("k", "i32");
    f.addLocal("j", "i32");
    f.addLocal("m", "i32");
    f.addLocal("mdiv2", "i32");
    f.addLocal("n", "i32");
    f.addLocal("pwm", "i32");
    f.addLocal("idx1", "i32");
    f.addLocal("idx2", "i32");
    const c = f.getCodeBuilder();
    const W = c.i32_const(module.alloc(n8f));
    const T = c.i32_const(module.alloc(n8g));
    const U = c.i32_const(module.alloc(n8g));
    f.addCode(
      c.call(prefix + "__reversePermutation", c.getLocal("px"), c.getLocal("bits")),
      c.setLocal("n", c.i32_shl(c.i32_const(1), c.getLocal("bits"))),
      c.setLocal("s", c.i32_const(1)),
      c.block(c.loop(
        c.br_if(
          1,
          c.i32_gt_u(
            c.getLocal("s"),
            c.getLocal("bits")
          )
        ),
        c.setLocal("m", c.i32_shl(c.i32_const(1), c.getLocal("s"))),
        c.setLocal(
          "pwm",
          c.i32_add(
            c.i32_const(ROOTs),
            c.i32_mul(
              c.getLocal("s"),
              c.i32_const(n8f)
            )
          )
        ),
        c.setLocal("k", c.i32_const(0)),
        c.block(c.loop(
          c.br_if(
            1,
            c.i32_ge_u(
              c.getLocal("k"),
              c.getLocal("n")
            )
          ),
          c.call(fPrefix + "_one", W),
          c.setLocal("mdiv2", c.i32_shr_u(c.getLocal("m"), c.i32_const(1))),
          c.setLocal("j", c.i32_const(0)),
          c.block(c.loop(
            c.br_if(
              1,
              c.i32_ge_u(
                c.getLocal("j"),
                c.getLocal("mdiv2")
              )
            ),
            c.setLocal(
              "idx1",
              c.i32_add(
                c.getLocal("px"),
                c.i32_mul(
                  c.i32_add(
                    c.getLocal("k"),
                    c.getLocal("j")
                  ),
                  c.i32_const(n8g)
                )
              )
            ),
            c.setLocal(
              "idx2",
              c.i32_add(
                c.getLocal("idx1"),
                c.i32_mul(
                  c.getLocal("mdiv2"),
                  c.i32_const(n8g)
                )
              )
            ),
            c.call(
              opGtimesF,
              c.getLocal("idx2"),
              W,
              T
            ),
            c.call(
              gPrefix + "_copy",
              c.getLocal("idx1"),
              U
            ),
            c.call(
              gPrefix + "_add",
              U,
              T,
              c.getLocal("idx1")
            ),
            c.call(
              gPrefix + "_sub",
              U,
              T,
              c.getLocal("idx2")
            ),
            c.call(
              fPrefix + "_mul",
              W,
              c.getLocal("pwm"),
              W
            ),
            c.setLocal("j", c.i32_add(c.getLocal("j"), c.i32_const(1))),
            c.br(0)
          )),
          c.setLocal("k", c.i32_add(c.getLocal("k"), c.getLocal("m"))),
          c.br(0)
        )),
        c.setLocal("s", c.i32_add(c.getLocal("s"), c.i32_const(1))),
        c.br(0)
      )),
      c.call(
        prefix + "__fftFinal",
        c.getLocal("px"),
        c.getLocal("bits"),
        c.getLocal("reverse"),
        c.getLocal("mulFactor")
      )
    );
  }
  function buildFinalInverse() {
    const f = module.addFunction(prefix + "__fftFinal");
    f.addParam("px", "i32");
    f.addParam("bits", "i32");
    f.addParam("reverse", "i32");
    f.addParam("mulFactor", "i32");
    f.addLocal("n", "i32");
    f.addLocal("ndiv2", "i32");
    f.addLocal("pInv2", "i32");
    f.addLocal("i", "i32");
    f.addLocal("mask", "i32");
    f.addLocal("idx1", "i32");
    f.addLocal("idx2", "i32");
    const c = f.getCodeBuilder();
    const T = c.i32_const(module.alloc(n8g));
    f.addCode(
      c.if(
        c.i32_and(
          c.i32_eqz(c.getLocal("reverse")),
          c.call(fPrefix + "_isOne", c.getLocal("mulFactor"))
        ),
        c.ret([])
      ),
      c.setLocal("n", c.i32_shl(c.i32_const(1), c.getLocal("bits"))),
      c.setLocal("mask", c.i32_sub(c.getLocal("n"), c.i32_const(1))),
      c.setLocal("i", c.i32_const(1)),
      c.setLocal(
        "ndiv2",
        c.i32_shr_u(
          c.getLocal("n"),
          c.i32_const(1)
        )
      ),
      c.block(c.loop(
        c.br_if(
          1,
          c.i32_ge_u(
            c.getLocal("i"),
            c.getLocal("ndiv2")
          )
        ),
        c.setLocal(
          "idx1",
          c.i32_add(
            c.getLocal("px"),
            c.i32_mul(
              c.getLocal("i"),
              c.i32_const(n8g)
            )
          )
        ),
        c.setLocal(
          "idx2",
          c.i32_add(
            c.getLocal("px"),
            c.i32_mul(
              c.i32_sub(
                c.getLocal("n"),
                c.getLocal("i")
              ),
              c.i32_const(n8g)
            )
          )
        ),
        c.if(
          c.getLocal("reverse"),
          c.if(
            c.call(fPrefix + "_isOne", c.getLocal("mulFactor")),
            [
              ...c.call(gPrefix + "_copy", c.getLocal("idx1"), T),
              ...c.call(gPrefix + "_copy", c.getLocal("idx2"), c.getLocal("idx1")),
              ...c.call(gPrefix + "_copy", T, c.getLocal("idx2"))
            ],
            [
              ...c.call(gPrefix + "_copy", c.getLocal("idx1"), T),
              ...c.call(opGtimesF, c.getLocal("idx2"), c.getLocal("mulFactor"), c.getLocal("idx1")),
              ...c.call(opGtimesF, T, c.getLocal("mulFactor"), c.getLocal("idx2"))
            ]
          ),
          c.if(
            c.call(fPrefix + "_isOne", c.getLocal("mulFactor")),
            [
              // Do nothing (It should not be here)
            ],
            [
              ...c.call(opGtimesF, c.getLocal("idx1"), c.getLocal("mulFactor"), c.getLocal("idx1")),
              ...c.call(opGtimesF, c.getLocal("idx2"), c.getLocal("mulFactor"), c.getLocal("idx2"))
            ]
          )
        ),
        c.setLocal("i", c.i32_add(c.getLocal("i"), c.i32_const(1))),
        c.br(0)
      )),
      c.if(
        c.call(fPrefix + "_isOne", c.getLocal("mulFactor")),
        [
          // Do nothing (It should not be here)
        ],
        [
          ...c.call(opGtimesF, c.getLocal("px"), c.getLocal("mulFactor"), c.getLocal("px")),
          ...c.setLocal(
            "idx2",
            c.i32_add(
              c.getLocal("px"),
              c.i32_mul(
                c.getLocal("ndiv2"),
                c.i32_const(n8g)
              )
            )
          ),
          ...c.call(opGtimesF, c.getLocal("idx2"), c.getLocal("mulFactor"), c.getLocal("idx2"))
        ]
      )
    );
  }
  function buildReversePermutation() {
    const f = module.addFunction(prefix + "__reversePermutation");
    f.addParam("px", "i32");
    f.addParam("bits", "i32");
    f.addLocal("n", "i32");
    f.addLocal("i", "i32");
    f.addLocal("ri", "i32");
    f.addLocal("idx1", "i32");
    f.addLocal("idx2", "i32");
    const c = f.getCodeBuilder();
    const T = c.i32_const(module.alloc(n8g));
    f.addCode(
      c.setLocal("n", c.i32_shl(c.i32_const(1), c.getLocal("bits"))),
      c.setLocal("i", c.i32_const(0)),
      c.block(c.loop(
        c.br_if(
          1,
          c.i32_eq(
            c.getLocal("i"),
            c.getLocal("n")
          )
        ),
        c.setLocal(
          "idx1",
          c.i32_add(
            c.getLocal("px"),
            c.i32_mul(
              c.getLocal("i"),
              c.i32_const(n8g)
            )
          )
        ),
        c.setLocal("ri", c.call(prefix + "__rev", c.getLocal("i"), c.getLocal("bits"))),
        c.setLocal(
          "idx2",
          c.i32_add(
            c.getLocal("px"),
            c.i32_mul(
              c.getLocal("ri"),
              c.i32_const(n8g)
            )
          )
        ),
        c.if(
          c.i32_lt_u(
            c.getLocal("i"),
            c.getLocal("ri")
          ),
          [
            ...c.call(gPrefix + "_copy", c.getLocal("idx1"), T),
            ...c.call(gPrefix + "_copy", c.getLocal("idx2"), c.getLocal("idx1")),
            ...c.call(gPrefix + "_copy", T, c.getLocal("idx2"))
          ]
        ),
        c.setLocal("i", c.i32_add(c.getLocal("i"), c.i32_const(1))),
        c.br(0)
      ))
    );
  }
  function buildRev() {
    const f = module.addFunction(prefix + "__rev");
    f.addParam("x", "i32");
    f.addParam("bits", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    f.addCode(
      c.i32_rotl(
        c.i32_add(
          c.i32_add(
            c.i32_shl(
              c.i32_load8_u(
                c.i32_and(
                  c.getLocal("x"),
                  c.i32_const(255)
                ),
                REVTABLE,
                0
              ),
              c.i32_const(24)
            ),
            c.i32_shl(
              c.i32_load8_u(
                c.i32_and(
                  c.i32_shr_u(
                    c.getLocal("x"),
                    c.i32_const(8)
                  ),
                  c.i32_const(255)
                ),
                REVTABLE,
                0
              ),
              c.i32_const(16)
            )
          ),
          c.i32_add(
            c.i32_shl(
              c.i32_load8_u(
                c.i32_and(
                  c.i32_shr_u(
                    c.getLocal("x"),
                    c.i32_const(16)
                  ),
                  c.i32_const(255)
                ),
                REVTABLE,
                0
              ),
              c.i32_const(8)
            ),
            c.i32_load8_u(
              c.i32_and(
                c.i32_shr_u(
                  c.getLocal("x"),
                  c.i32_const(24)
                ),
                c.i32_const(255)
              ),
              REVTABLE,
              0
            )
          )
        ),
        c.getLocal("bits")
      )
    );
  }
  function buildFFTJoin() {
    const f = module.addFunction(prefix + "_fftJoin");
    f.addParam("pBuff1", "i32");
    f.addParam("pBuff2", "i32");
    f.addParam("n", "i32");
    f.addParam("first", "i32");
    f.addParam("inc", "i32");
    f.addLocal("idx1", "i32");
    f.addLocal("idx2", "i32");
    f.addLocal("i", "i32");
    const c = f.getCodeBuilder();
    const W = c.i32_const(module.alloc(n8f));
    const T = c.i32_const(module.alloc(n8g));
    const U = c.i32_const(module.alloc(n8g));
    f.addCode(
      c.call(fPrefix + "_copy", c.getLocal("first"), W),
      c.setLocal("i", c.i32_const(0)),
      c.block(c.loop(
        c.br_if(
          1,
          c.i32_eq(
            c.getLocal("i"),
            c.getLocal("n")
          )
        ),
        c.setLocal(
          "idx1",
          c.i32_add(
            c.getLocal("pBuff1"),
            c.i32_mul(
              c.getLocal("i"),
              c.i32_const(n8g)
            )
          )
        ),
        c.setLocal(
          "idx2",
          c.i32_add(
            c.getLocal("pBuff2"),
            c.i32_mul(
              c.getLocal("i"),
              c.i32_const(n8g)
            )
          )
        ),
        c.call(
          opGtimesF,
          c.getLocal("idx2"),
          W,
          T
        ),
        c.call(
          gPrefix + "_copy",
          c.getLocal("idx1"),
          U
        ),
        c.call(
          gPrefix + "_add",
          U,
          T,
          c.getLocal("idx1")
        ),
        c.call(
          gPrefix + "_sub",
          U,
          T,
          c.getLocal("idx2")
        ),
        c.call(
          fPrefix + "_mul",
          W,
          c.getLocal("inc"),
          W
        ),
        c.setLocal("i", c.i32_add(c.getLocal("i"), c.i32_const(1))),
        c.br(0)
      ))
    );
  }
  function buildFFTJoinExt() {
    const f = module.addFunction(prefix + "_fftJoinExt");
    f.addParam("pBuff1", "i32");
    f.addParam("pBuff2", "i32");
    f.addParam("n", "i32");
    f.addParam("first", "i32");
    f.addParam("inc", "i32");
    f.addParam("totalBits", "i32");
    f.addLocal("idx1", "i32");
    f.addLocal("idx2", "i32");
    f.addLocal("i", "i32");
    f.addLocal("pShiftToM", "i32");
    const c = f.getCodeBuilder();
    const W = c.i32_const(module.alloc(n8f));
    const U = c.i32_const(module.alloc(n8g));
    f.addCode(
      c.setLocal(
        "pShiftToM",
        c.i32_add(
          c.i32_const(SHIFT_TO_M),
          c.i32_mul(
            c.getLocal("totalBits"),
            c.i32_const(n8f)
          )
        )
      ),
      c.call(fPrefix + "_copy", c.getLocal("first"), W),
      c.setLocal("i", c.i32_const(0)),
      c.block(c.loop(
        c.br_if(
          1,
          c.i32_eq(
            c.getLocal("i"),
            c.getLocal("n")
          )
        ),
        c.setLocal(
          "idx1",
          c.i32_add(
            c.getLocal("pBuff1"),
            c.i32_mul(
              c.getLocal("i"),
              c.i32_const(n8g)
            )
          )
        ),
        c.setLocal(
          "idx2",
          c.i32_add(
            c.getLocal("pBuff2"),
            c.i32_mul(
              c.getLocal("i"),
              c.i32_const(n8g)
            )
          )
        ),
        c.call(
          gPrefix + "_add",
          c.getLocal("idx1"),
          c.getLocal("idx2"),
          U
        ),
        c.call(
          opGtimesF,
          c.getLocal("idx2"),
          c.getLocal("pShiftToM"),
          c.getLocal("idx2")
        ),
        c.call(
          gPrefix + "_add",
          c.getLocal("idx1"),
          c.getLocal("idx2"),
          c.getLocal("idx2")
        ),
        c.call(
          opGtimesF,
          c.getLocal("idx2"),
          W,
          c.getLocal("idx2")
        ),
        c.call(
          gPrefix + "_copy",
          U,
          c.getLocal("idx1")
        ),
        c.call(
          fPrefix + "_mul",
          W,
          c.getLocal("inc"),
          W
        ),
        c.setLocal("i", c.i32_add(c.getLocal("i"), c.i32_const(1))),
        c.br(0)
      ))
    );
  }
  function buildFFTJoinExtInv() {
    const f = module.addFunction(prefix + "_fftJoinExtInv");
    f.addParam("pBuff1", "i32");
    f.addParam("pBuff2", "i32");
    f.addParam("n", "i32");
    f.addParam("first", "i32");
    f.addParam("inc", "i32");
    f.addParam("totalBits", "i32");
    f.addLocal("idx1", "i32");
    f.addLocal("idx2", "i32");
    f.addLocal("i", "i32");
    f.addLocal("pShiftToM", "i32");
    f.addLocal("pSConst", "i32");
    const c = f.getCodeBuilder();
    const W = c.i32_const(module.alloc(n8f));
    const U = c.i32_const(module.alloc(n8g));
    f.addCode(
      c.setLocal(
        "pShiftToM",
        c.i32_add(
          c.i32_const(SHIFT_TO_M),
          c.i32_mul(
            c.getLocal("totalBits"),
            c.i32_const(n8f)
          )
        )
      ),
      c.setLocal(
        "pSConst",
        c.i32_add(
          c.i32_const(SCONST),
          c.i32_mul(
            c.getLocal("totalBits"),
            c.i32_const(n8f)
          )
        )
      ),
      c.call(fPrefix + "_copy", c.getLocal("first"), W),
      c.setLocal("i", c.i32_const(0)),
      c.block(c.loop(
        c.br_if(
          1,
          c.i32_eq(
            c.getLocal("i"),
            c.getLocal("n")
          )
        ),
        c.setLocal(
          "idx1",
          c.i32_add(
            c.getLocal("pBuff1"),
            c.i32_mul(
              c.getLocal("i"),
              c.i32_const(n8g)
            )
          )
        ),
        c.setLocal(
          "idx2",
          c.i32_add(
            c.getLocal("pBuff2"),
            c.i32_mul(
              c.getLocal("i"),
              c.i32_const(n8g)
            )
          )
        ),
        c.call(
          opGtimesF,
          c.getLocal("idx2"),
          W,
          U
        ),
        c.call(
          gPrefix + "_sub",
          c.getLocal("idx1"),
          U,
          c.getLocal("idx2")
        ),
        c.call(
          opGtimesF,
          c.getLocal("idx2"),
          c.getLocal("pSConst"),
          c.getLocal("idx2")
        ),
        c.call(
          opGtimesF,
          c.getLocal("idx1"),
          c.getLocal("pShiftToM"),
          c.getLocal("idx1")
        ),
        c.call(
          gPrefix + "_sub",
          U,
          c.getLocal("idx1"),
          c.getLocal("idx1")
        ),
        c.call(
          opGtimesF,
          c.getLocal("idx1"),
          c.getLocal("pSConst"),
          c.getLocal("idx1")
        ),
        c.call(
          fPrefix + "_mul",
          W,
          c.getLocal("inc"),
          W
        ),
        c.setLocal("i", c.i32_add(c.getLocal("i"), c.i32_const(1))),
        c.br(0)
      ))
    );
  }
  function buildPrepareLagrangeEvaluation() {
    const f = module.addFunction(prefix + "_prepareLagrangeEvaluation");
    f.addParam("pBuff1", "i32");
    f.addParam("pBuff2", "i32");
    f.addParam("n", "i32");
    f.addParam("first", "i32");
    f.addParam("inc", "i32");
    f.addParam("totalBits", "i32");
    f.addLocal("idx1", "i32");
    f.addLocal("idx2", "i32");
    f.addLocal("i", "i32");
    f.addLocal("pShiftToM", "i32");
    f.addLocal("pSConst", "i32");
    const c = f.getCodeBuilder();
    const W = c.i32_const(module.alloc(n8f));
    const U = c.i32_const(module.alloc(n8g));
    f.addCode(
      c.setLocal(
        "pShiftToM",
        c.i32_add(
          c.i32_const(SHIFT_TO_M),
          c.i32_mul(
            c.getLocal("totalBits"),
            c.i32_const(n8f)
          )
        )
      ),
      c.setLocal(
        "pSConst",
        c.i32_add(
          c.i32_const(SCONST),
          c.i32_mul(
            c.getLocal("totalBits"),
            c.i32_const(n8f)
          )
        )
      ),
      c.call(fPrefix + "_copy", c.getLocal("first"), W),
      c.setLocal("i", c.i32_const(0)),
      c.block(c.loop(
        c.br_if(
          1,
          c.i32_eq(
            c.getLocal("i"),
            c.getLocal("n")
          )
        ),
        c.setLocal(
          "idx1",
          c.i32_add(
            c.getLocal("pBuff1"),
            c.i32_mul(
              c.getLocal("i"),
              c.i32_const(n8g)
            )
          )
        ),
        c.setLocal(
          "idx2",
          c.i32_add(
            c.getLocal("pBuff2"),
            c.i32_mul(
              c.getLocal("i"),
              c.i32_const(n8g)
            )
          )
        ),
        c.call(
          opGtimesF,
          c.getLocal("idx1"),
          c.getLocal("pShiftToM"),
          U
        ),
        c.call(
          gPrefix + "_sub",
          c.getLocal("idx2"),
          U,
          U
        ),
        c.call(
          gPrefix + "_sub",
          c.getLocal("idx1"),
          c.getLocal("idx2"),
          c.getLocal("idx2")
        ),
        c.call(
          opGtimesF,
          U,
          c.getLocal("pSConst"),
          c.getLocal("idx1")
        ),
        c.call(
          opGtimesF,
          c.getLocal("idx2"),
          W,
          c.getLocal("idx2")
        ),
        c.call(
          fPrefix + "_mul",
          W,
          c.getLocal("inc"),
          W
        ),
        c.setLocal("i", c.i32_add(c.getLocal("i"), c.i32_const(1))),
        c.br(0)
      ))
    );
  }
  function buildFFTMix() {
    const f = module.addFunction(prefix + "_fftMix");
    f.addParam("pBuff", "i32");
    f.addParam("n", "i32");
    f.addParam("exp", "i32");
    f.addLocal("nGroups", "i32");
    f.addLocal("nPerGroup", "i32");
    f.addLocal("nPerGroupDiv2", "i32");
    f.addLocal("pairOffset", "i32");
    f.addLocal("idx1", "i32");
    f.addLocal("idx2", "i32");
    f.addLocal("i", "i32");
    f.addLocal("j", "i32");
    f.addLocal("pwm", "i32");
    const c = f.getCodeBuilder();
    const W = c.i32_const(module.alloc(n8f));
    const T = c.i32_const(module.alloc(n8g));
    const U = c.i32_const(module.alloc(n8g));
    f.addCode(
      c.setLocal("nPerGroup", c.i32_shl(c.i32_const(1), c.getLocal("exp"))),
      c.setLocal("nPerGroupDiv2", c.i32_shr_u(c.getLocal("nPerGroup"), c.i32_const(1))),
      c.setLocal("nGroups", c.i32_shr_u(c.getLocal("n"), c.getLocal("exp"))),
      c.setLocal("pairOffset", c.i32_mul(c.getLocal("nPerGroupDiv2"), c.i32_const(n8g))),
      c.setLocal(
        "pwm",
        c.i32_add(
          c.i32_const(ROOTs),
          c.i32_mul(
            c.getLocal("exp"),
            c.i32_const(n8f)
          )
        )
      ),
      c.setLocal("i", c.i32_const(0)),
      c.block(c.loop(
        c.br_if(
          1,
          c.i32_eq(
            c.getLocal("i"),
            c.getLocal("nGroups")
          )
        ),
        c.call(fPrefix + "_one", W),
        c.setLocal("j", c.i32_const(0)),
        c.block(c.loop(
          c.br_if(
            1,
            c.i32_eq(
              c.getLocal("j"),
              c.getLocal("nPerGroupDiv2")
            )
          ),
          c.setLocal(
            "idx1",
            c.i32_add(
              c.getLocal("pBuff"),
              c.i32_mul(
                c.i32_add(
                  c.i32_mul(
                    c.getLocal("i"),
                    c.getLocal("nPerGroup")
                  ),
                  c.getLocal("j")
                ),
                c.i32_const(n8g)
              )
            )
          ),
          c.setLocal(
            "idx2",
            c.i32_add(
              c.getLocal("idx1"),
              c.getLocal("pairOffset")
            )
          ),
          c.call(
            opGtimesF,
            c.getLocal("idx2"),
            W,
            T
          ),
          c.call(
            gPrefix + "_copy",
            c.getLocal("idx1"),
            U
          ),
          c.call(
            gPrefix + "_add",
            U,
            T,
            c.getLocal("idx1")
          ),
          c.call(
            gPrefix + "_sub",
            U,
            T,
            c.getLocal("idx2")
          ),
          c.call(
            fPrefix + "_mul",
            W,
            c.getLocal("pwm"),
            W
          ),
          c.setLocal("j", c.i32_add(c.getLocal("j"), c.i32_const(1))),
          c.br(0)
        )),
        c.setLocal("i", c.i32_add(c.getLocal("i"), c.i32_const(1))),
        c.br(0)
      ))
    );
  }
  function buildFFTFinal() {
    const f = module.addFunction(prefix + "_fftFinal");
    f.addParam("pBuff", "i32");
    f.addParam("n", "i32");
    f.addParam("factor", "i32");
    f.addLocal("idx1", "i32");
    f.addLocal("idx2", "i32");
    f.addLocal("i", "i32");
    f.addLocal("ndiv2", "i32");
    const c = f.getCodeBuilder();
    const T = c.i32_const(module.alloc(n8g));
    f.addCode(
      c.setLocal("ndiv2", c.i32_shr_u(c.getLocal("n"), c.i32_const(1))),
      c.if(
        c.i32_and(
          c.getLocal("n"),
          c.i32_const(1)
        ),
        c.call(
          opGtimesF,
          c.i32_add(
            c.getLocal("pBuff"),
            c.i32_mul(
              c.getLocal("ndiv2"),
              c.i32_const(n8g)
            )
          ),
          c.getLocal("factor"),
          c.i32_add(
            c.getLocal("pBuff"),
            c.i32_mul(
              c.getLocal("ndiv2"),
              c.i32_const(n8g)
            )
          )
        )
      ),
      c.setLocal("i", c.i32_const(0)),
      c.block(c.loop(
        c.br_if(
          1,
          c.i32_ge_u(
            c.getLocal("i"),
            c.getLocal("ndiv2")
          )
        ),
        c.setLocal(
          "idx1",
          c.i32_add(
            c.getLocal("pBuff"),
            c.i32_mul(
              c.getLocal("i"),
              c.i32_const(n8g)
            )
          )
        ),
        c.setLocal(
          "idx2",
          c.i32_add(
            c.getLocal("pBuff"),
            c.i32_mul(
              c.i32_sub(
                c.i32_sub(
                  c.getLocal("n"),
                  c.i32_const(1)
                ),
                c.getLocal("i")
              ),
              c.i32_const(n8g)
            )
          )
        ),
        c.call(
          opGtimesF,
          c.getLocal("idx2"),
          c.getLocal("factor"),
          T
        ),
        c.call(
          opGtimesF,
          c.getLocal("idx1"),
          c.getLocal("factor"),
          c.getLocal("idx2")
        ),
        c.call(
          gPrefix + "_copy",
          T,
          c.getLocal("idx1")
        ),
        c.setLocal("i", c.i32_add(c.getLocal("i"), c.i32_const(1))),
        c.br(0)
      ))
    );
  }
  buildRev();
  buildReversePermutation();
  buildFinalInverse();
  buildRawFFT();
  buildLog2();
  buildFFT3();
  buildIFFT();
  buildFFTJoin();
  buildFFTJoinExt();
  buildFFTJoinExtInv();
  buildFFTMix();
  buildFFTFinal();
  buildPrepareLagrangeEvaluation();
  module.exportFunction(prefix + "_fft");
  module.exportFunction(prefix + "_ifft");
  module.exportFunction(prefix + "_rawfft");
  module.exportFunction(prefix + "_fftJoin");
  module.exportFunction(prefix + "_fftJoinExt");
  module.exportFunction(prefix + "_fftJoinExtInv");
  module.exportFunction(prefix + "_fftMix");
  module.exportFunction(prefix + "_fftFinal");
  module.exportFunction(prefix + "_prepareLagrangeEvaluation");
};
var build_pol = function buildPol(module, prefix, prefixField) {
  const n64 = module.modules[prefixField].n64;
  const n8 = n64 * 8;
  function buildZero() {
    const f = module.addFunction(prefix + "_zero");
    f.addParam("px", "i32");
    f.addParam("n", "i32");
    f.addLocal("lastp", "i32");
    f.addLocal("p", "i32");
    const c = f.getCodeBuilder();
    f.addCode(
      c.setLocal("p", c.getLocal("px")),
      c.setLocal(
        "lastp",
        c.i32_add(
          c.getLocal("px"),
          c.i32_mul(
            c.getLocal("n"),
            c.i32_const(n8)
          )
        )
      ),
      c.block(c.loop(
        c.br_if(
          1,
          c.i32_eq(
            c.getLocal("p"),
            c.getLocal("lastp")
          )
        ),
        c.call(prefixField + "_zero", c.getLocal("p")),
        c.setLocal("p", c.i32_add(c.getLocal("p"), c.i32_const(n8))),
        c.br(0)
      ))
    );
  }
  function buildConstructLC() {
    const f = module.addFunction(prefix + "_constructLC");
    f.addParam("ppolynomials", "i32");
    f.addParam("psignals", "i32");
    f.addParam("nSignals", "i32");
    f.addParam("pres", "i32");
    f.addLocal("i", "i32");
    f.addLocal("j", "i32");
    f.addLocal("pp", "i32");
    f.addLocal("ps", "i32");
    f.addLocal("pd", "i32");
    f.addLocal("ncoefs", "i32");
    const c = f.getCodeBuilder();
    const aux = c.i32_const(module.alloc(n8));
    f.addCode(
      c.setLocal("i", c.i32_const(0)),
      c.setLocal("pp", c.getLocal("ppolynomials")),
      c.setLocal("ps", c.getLocal("psignals")),
      c.block(c.loop(
        c.br_if(
          1,
          c.i32_eq(
            c.getLocal("i"),
            c.getLocal("nSignals")
          )
        ),
        c.setLocal("ncoefs", c.i32_load(c.getLocal("pp"))),
        c.setLocal("pp", c.i32_add(c.getLocal("pp"), c.i32_const(4))),
        c.setLocal("j", c.i32_const(0)),
        c.block(c.loop(
          c.br_if(
            1,
            c.i32_eq(
              c.getLocal("j"),
              c.getLocal("ncoefs")
            )
          ),
          c.setLocal(
            "pd",
            c.i32_add(
              c.getLocal("pres"),
              c.i32_mul(
                c.i32_load(c.getLocal("pp")),
                c.i32_const(n8)
              )
            )
          ),
          c.setLocal("pp", c.i32_add(c.getLocal("pp"), c.i32_const(4))),
          c.call(
            prefixField + "_mul",
            c.getLocal("ps"),
            c.getLocal("pp"),
            aux
          ),
          c.call(
            prefixField + "_add",
            aux,
            c.getLocal("pd"),
            c.getLocal("pd")
          ),
          c.setLocal("pp", c.i32_add(c.getLocal("pp"), c.i32_const(n8))),
          c.setLocal("j", c.i32_add(c.getLocal("j"), c.i32_const(1))),
          c.br(0)
        )),
        c.setLocal("ps", c.i32_add(c.getLocal("ps"), c.i32_const(n8))),
        c.setLocal("i", c.i32_add(c.getLocal("i"), c.i32_const(1))),
        c.br(0)
      ))
    );
  }
  buildZero();
  buildConstructLC();
  module.exportFunction(prefix + "_zero");
  module.exportFunction(prefix + "_constructLC");
  return prefix;
};
var build_qap = function buildQAP(module, prefix, prefixField) {
  const n64 = module.modules[prefixField].n64;
  const n8 = n64 * 8;
  function buildBuildABC() {
    const f = module.addFunction(prefix + "_buildABC");
    f.addParam("pCoefs", "i32");
    f.addParam("nCoefs", "i32");
    f.addParam("pWitness", "i32");
    f.addParam("pA", "i32");
    f.addParam("pB", "i32");
    f.addParam("pC", "i32");
    f.addParam("offsetOut", "i32");
    f.addParam("nOut", "i32");
    f.addParam("offsetWitness", "i32");
    f.addParam("nWitness", "i32");
    f.addLocal("it", "i32");
    f.addLocal("ita", "i32");
    f.addLocal("itb", "i32");
    f.addLocal("last", "i32");
    f.addLocal("m", "i32");
    f.addLocal("c", "i32");
    f.addLocal("s", "i32");
    f.addLocal("pOut", "i32");
    const c = f.getCodeBuilder();
    const aux = c.i32_const(module.alloc(n8));
    f.addCode(
      // Set output a and b to 0
      c.setLocal("ita", c.getLocal("pA")),
      c.setLocal("itb", c.getLocal("pB")),
      c.setLocal(
        "last",
        c.i32_add(
          c.getLocal("pA"),
          c.i32_mul(
            c.getLocal("nOut"),
            c.i32_const(n8)
          )
        )
      ),
      c.block(c.loop(
        c.br_if(
          1,
          c.i32_eq(
            c.getLocal("ita"),
            c.getLocal("last")
          )
        ),
        c.call(prefixField + "_zero", c.getLocal("ita")),
        c.call(prefixField + "_zero", c.getLocal("itb")),
        c.setLocal("ita", c.i32_add(c.getLocal("ita"), c.i32_const(n8))),
        c.setLocal("itb", c.i32_add(c.getLocal("itb"), c.i32_const(n8))),
        c.br(0)
      )),
      c.setLocal("it", c.getLocal("pCoefs")),
      c.setLocal(
        "last",
        c.i32_add(
          c.getLocal("pCoefs"),
          c.i32_mul(
            c.getLocal("nCoefs"),
            c.i32_const(n8 + 12)
          )
        )
      ),
      c.block(c.loop(
        c.br_if(
          1,
          c.i32_eq(
            c.getLocal("it"),
            c.getLocal("last")
          )
        ),
        c.setLocal(
          "s",
          c.i32_load(c.getLocal("it"), 8)
        ),
        c.if(
          c.i32_or(
            c.i32_lt_u(
              c.getLocal("s"),
              c.getLocal("offsetWitness")
            ),
            c.i32_ge_u(
              c.getLocal("s"),
              c.i32_add(
                c.getLocal("offsetWitness"),
                c.getLocal("nWitness")
              )
            )
          ),
          [
            ...c.setLocal("it", c.i32_add(c.getLocal("it"), c.i32_const(n8 + 12))),
            ...c.br(1)
          ]
        ),
        c.setLocal(
          "m",
          c.i32_load(c.getLocal("it"))
        ),
        c.if(
          c.i32_eq(c.getLocal("m"), c.i32_const(0)),
          c.setLocal("pOut", c.getLocal("pA")),
          c.if(
            c.i32_eq(c.getLocal("m"), c.i32_const(1)),
            c.setLocal("pOut", c.getLocal("pB")),
            [
              ...c.setLocal("it", c.i32_add(c.getLocal("it"), c.i32_const(n8 + 12))),
              ...c.br(1)
            ]
          )
        ),
        c.setLocal(
          "c",
          c.i32_load(c.getLocal("it"), 4)
        ),
        c.if(
          c.i32_or(
            c.i32_lt_u(
              c.getLocal("c"),
              c.getLocal("offsetOut")
            ),
            c.i32_ge_u(
              c.getLocal("c"),
              c.i32_add(
                c.getLocal("offsetOut"),
                c.getLocal("nOut")
              )
            )
          ),
          [
            ...c.setLocal("it", c.i32_add(c.getLocal("it"), c.i32_const(n8 + 12))),
            ...c.br(1)
          ]
        ),
        c.setLocal(
          "pOut",
          c.i32_add(
            c.getLocal("pOut"),
            c.i32_mul(
              c.i32_sub(
                c.getLocal("c"),
                c.getLocal("offsetOut")
              ),
              c.i32_const(n8)
            )
          )
        ),
        c.call(
          prefixField + "_mul",
          c.i32_add(
            c.getLocal("pWitness"),
            c.i32_mul(
              c.i32_sub(c.getLocal("s"), c.getLocal("offsetWitness")),
              c.i32_const(n8)
            )
          ),
          c.i32_add(c.getLocal("it"), c.i32_const(12)),
          aux
        ),
        c.call(
          prefixField + "_add",
          c.getLocal("pOut"),
          aux,
          c.getLocal("pOut")
        ),
        c.setLocal("it", c.i32_add(c.getLocal("it"), c.i32_const(n8 + 12))),
        c.br(0)
      )),
      c.setLocal("ita", c.getLocal("pA")),
      c.setLocal("itb", c.getLocal("pB")),
      c.setLocal("it", c.getLocal("pC")),
      c.setLocal(
        "last",
        c.i32_add(
          c.getLocal("pA"),
          c.i32_mul(
            c.getLocal("nOut"),
            c.i32_const(n8)
          )
        )
      ),
      c.block(c.loop(
        c.br_if(
          1,
          c.i32_eq(
            c.getLocal("ita"),
            c.getLocal("last")
          )
        ),
        c.call(
          prefixField + "_mul",
          c.getLocal("ita"),
          c.getLocal("itb"),
          c.getLocal("it")
        ),
        c.setLocal("ita", c.i32_add(c.getLocal("ita"), c.i32_const(n8))),
        c.setLocal("itb", c.i32_add(c.getLocal("itb"), c.i32_const(n8))),
        c.setLocal("it", c.i32_add(c.getLocal("it"), c.i32_const(n8))),
        c.br(0)
      ))
    );
  }
  function buildJoinABC() {
    const f = module.addFunction(prefix + "_joinABC");
    f.addParam("pA", "i32");
    f.addParam("pB", "i32");
    f.addParam("pC", "i32");
    f.addParam("n", "i32");
    f.addParam("pP", "i32");
    f.addLocal("ita", "i32");
    f.addLocal("itb", "i32");
    f.addLocal("itc", "i32");
    f.addLocal("itp", "i32");
    f.addLocal("last", "i32");
    const c = f.getCodeBuilder();
    const aux = c.i32_const(module.alloc(n8));
    f.addCode(
      c.setLocal("ita", c.getLocal("pA")),
      c.setLocal("itb", c.getLocal("pB")),
      c.setLocal("itc", c.getLocal("pC")),
      c.setLocal("itp", c.getLocal("pP")),
      c.setLocal(
        "last",
        c.i32_add(
          c.getLocal("pA"),
          c.i32_mul(
            c.getLocal("n"),
            c.i32_const(n8)
          )
        )
      ),
      c.block(c.loop(
        c.br_if(
          1,
          c.i32_eq(
            c.getLocal("ita"),
            c.getLocal("last")
          )
        ),
        c.call(
          prefixField + "_mul",
          c.getLocal("ita"),
          c.getLocal("itb"),
          aux
        ),
        c.call(
          prefixField + "_sub",
          aux,
          c.getLocal("itc"),
          c.getLocal("itp")
        ),
        c.setLocal("ita", c.i32_add(c.getLocal("ita"), c.i32_const(n8))),
        c.setLocal("itb", c.i32_add(c.getLocal("itb"), c.i32_const(n8))),
        c.setLocal("itc", c.i32_add(c.getLocal("itc"), c.i32_const(n8))),
        c.setLocal("itp", c.i32_add(c.getLocal("itp"), c.i32_const(n8))),
        c.br(0)
      ))
    );
  }
  function buildBatchAdd() {
    const f = module.addFunction(prefix + "_batchAdd");
    f.addParam("pa", "i32");
    f.addParam("pb", "i32");
    f.addParam("n", "i32");
    f.addParam("pr", "i32");
    f.addLocal("ita", "i32");
    f.addLocal("itb", "i32");
    f.addLocal("itr", "i32");
    f.addLocal("last", "i32");
    const c = f.getCodeBuilder();
    f.addCode(
      c.setLocal("ita", c.getLocal("pa")),
      c.setLocal("itb", c.getLocal("pb")),
      c.setLocal("itr", c.getLocal("pr")),
      c.setLocal(
        "last",
        c.i32_add(
          c.getLocal("pa"),
          c.i32_mul(
            c.getLocal("n"),
            c.i32_const(n8)
          )
        )
      ),
      c.block(c.loop(
        c.br_if(
          1,
          c.i32_eq(
            c.getLocal("ita"),
            c.getLocal("last")
          )
        ),
        c.call(
          prefixField + "_add",
          c.getLocal("ita"),
          c.getLocal("itb"),
          c.getLocal("itr")
        ),
        c.setLocal("ita", c.i32_add(c.getLocal("ita"), c.i32_const(n8))),
        c.setLocal("itb", c.i32_add(c.getLocal("itb"), c.i32_const(n8))),
        c.setLocal("itr", c.i32_add(c.getLocal("itr"), c.i32_const(n8))),
        c.br(0)
      ))
    );
  }
  buildBuildABC();
  buildJoinABC();
  buildBatchAdd();
  module.exportFunction(prefix + "_buildABC");
  module.exportFunction(prefix + "_joinABC");
  module.exportFunction(prefix + "_batchAdd");
  return prefix;
};
var build_applykey = function buildApplyKey(module, fnName, gPrefix, frPrefix, sizeGIn, sizeGOut, sizeF, opGtimesF) {
  const f = module.addFunction(fnName);
  f.addParam("pIn", "i32");
  f.addParam("n", "i32");
  f.addParam("pFirst", "i32");
  f.addParam("pInc", "i32");
  f.addParam("pOut", "i32");
  f.addLocal("pOldFree", "i32");
  f.addLocal("i", "i32");
  f.addLocal("pFrom", "i32");
  f.addLocal("pTo", "i32");
  const c = f.getCodeBuilder();
  const t = c.i32_const(module.alloc(sizeF));
  f.addCode(
    c.setLocal("pFrom", c.getLocal("pIn")),
    c.setLocal("pTo", c.getLocal("pOut"))
  );
  f.addCode(
    c.call(
      frPrefix + "_copy",
      c.getLocal("pFirst"),
      t
    )
  );
  f.addCode(
    c.setLocal("i", c.i32_const(0)),
    c.block(c.loop(
      c.br_if(1, c.i32_eq(c.getLocal("i"), c.getLocal("n"))),
      c.call(
        opGtimesF,
        c.getLocal("pFrom"),
        t,
        c.getLocal("pTo")
      ),
      c.setLocal("pFrom", c.i32_add(c.getLocal("pFrom"), c.i32_const(sizeGIn))),
      c.setLocal("pTo", c.i32_add(c.getLocal("pTo"), c.i32_const(sizeGOut))),
      // t = t* inc
      c.call(
        frPrefix + "_mul",
        t,
        c.getLocal("pInc"),
        t
      ),
      c.setLocal("i", c.i32_add(c.getLocal("i"), c.i32_const(1))),
      c.br(0)
    ))
  );
  module.exportFunction(fnName);
};
var utils$2 = utils$6;
var buildF1m$1 = build_f1m;
var buildF1$1 = build_f1;
var buildF2m$1 = build_f2m;
var buildF3m$1 = build_f3m;
var buildCurve$1 = build_curve_jacobian_a0;
var buildFFT$2 = build_fft;
var buildPol$1 = build_pol;
var buildQAP$1 = build_qap;
var buildApplyKey$1 = build_applykey;
var { bitLength: bitLength$2, modInv, isOdd: isOdd$1, isNegative: isNegative$2 } = bigint;
var build_bn128 = function buildBN128(module, _prefix) {
  const prefix = _prefix || "bn128";
  if (module.modules[prefix]) return prefix;
  const q = 21888242871839275222246405745257275088696311157297823662689037894645226208583n;
  const r = 21888242871839275222246405745257275088548364400416034343698204186575808495617n;
  const n64 = Math.floor((bitLength$2(q - 1n) - 1) / 64) + 1;
  const n8 = n64 * 8;
  const frsize = n8;
  const f1size = n8;
  const f2size = f1size * 2;
  const ftsize = f1size * 12;
  const pr = module.alloc(utils$2.bigInt2BytesLE(r, frsize));
  const f1mPrefix = buildF1m$1(module, q, "f1m");
  buildF1$1(module, r, "fr", "frm");
  const pG1b = module.alloc(utils$2.bigInt2BytesLE(toMontgomery(3n), f1size));
  const g1mPrefix = buildCurve$1(module, "g1m", "f1m", pG1b);
  buildFFT$2(module, "frm", "frm", "frm", "frm_mul");
  buildPol$1(module, "pol", "frm");
  buildQAP$1(module, "qap", "frm");
  const f2mPrefix = buildF2m$1(module, "f1m_neg", "f2m", "f1m");
  const pG2b = module.alloc([
    ...utils$2.bigInt2BytesLE(toMontgomery(19485874751759354771024239261021720505790618469301721065564631296452457478373n), f1size),
    ...utils$2.bigInt2BytesLE(toMontgomery(266929791119991161246907387137283842545076965332900288569378510910307636690n), f1size)
  ]);
  const g2mPrefix = buildCurve$1(module, "g2m", "f2m", pG2b);
  function buildGTimesFr(fnName, opMul) {
    const f = module.addFunction(fnName);
    f.addParam("pG", "i32");
    f.addParam("pFr", "i32");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    const AUX = c.i32_const(module.alloc(n8));
    f.addCode(
      c.call("frm_fromMontgomery", c.getLocal("pFr"), AUX),
      c.call(
        opMul,
        c.getLocal("pG"),
        AUX,
        c.i32_const(n8),
        c.getLocal("pr")
      )
    );
    module.exportFunction(fnName);
  }
  buildGTimesFr("g1m_timesFr", "g1m_timesScalar");
  buildFFT$2(module, "g1m", "g1m", "frm", "g1m_timesFr");
  buildGTimesFr("g2m_timesFr", "g2m_timesScalar");
  buildFFT$2(module, "g2m", "g2m", "frm", "g2m_timesFr");
  buildGTimesFr("g1m_timesFrAffine", "g1m_timesScalarAffine");
  buildGTimesFr("g2m_timesFrAffine", "g2m_timesScalarAffine");
  buildApplyKey$1(module, "frm_batchApplyKey", "fmr", "frm", n8, n8, n8, "frm_mul");
  buildApplyKey$1(module, "g1m_batchApplyKey", "g1m", "frm", n8 * 3, n8 * 3, n8, "g1m_timesFr");
  buildApplyKey$1(module, "g1m_batchApplyKeyMixed", "g1m", "frm", n8 * 2, n8 * 3, n8, "g1m_timesFrAffine");
  buildApplyKey$1(module, "g2m_batchApplyKey", "g2m", "frm", n8 * 2 * 3, n8 * 3 * 2, n8, "g2m_timesFr");
  buildApplyKey$1(module, "g2m_batchApplyKeyMixed", "g2m", "frm", n8 * 2 * 2, n8 * 3 * 2, n8, "g2m_timesFrAffine");
  function toMontgomery(a) {
    return BigInt(a) * (1n << BigInt(f1size * 8)) % q;
  }
  const G1gen = [
    1n,
    2n,
    1n
  ];
  const pG1gen = module.alloc(
    [
      ...utils$2.bigInt2BytesLE(toMontgomery(G1gen[0]), f1size),
      ...utils$2.bigInt2BytesLE(toMontgomery(G1gen[1]), f1size),
      ...utils$2.bigInt2BytesLE(toMontgomery(G1gen[2]), f1size)
    ]
  );
  const G1zero = [
    0n,
    1n,
    0n
  ];
  const pG1zero = module.alloc(
    [
      ...utils$2.bigInt2BytesLE(toMontgomery(G1zero[0]), f1size),
      ...utils$2.bigInt2BytesLE(toMontgomery(G1zero[1]), f1size),
      ...utils$2.bigInt2BytesLE(toMontgomery(G1zero[2]), f1size)
    ]
  );
  const G2gen = [
    [
      10857046999023057135944570762232829481370756359578518086990519993285655852781n,
      11559732032986387107991004021392285783925812861821192530917403151452391805634n
    ],
    [
      8495653923123431417604973247489272438418190587263600148770280649306958101930n,
      4082367875863433681332203403145435568316851327593401208105741076214120093531n
    ],
    [
      1n,
      0n
    ]
  ];
  const pG2gen = module.alloc(
    [
      ...utils$2.bigInt2BytesLE(toMontgomery(G2gen[0][0]), f1size),
      ...utils$2.bigInt2BytesLE(toMontgomery(G2gen[0][1]), f1size),
      ...utils$2.bigInt2BytesLE(toMontgomery(G2gen[1][0]), f1size),
      ...utils$2.bigInt2BytesLE(toMontgomery(G2gen[1][1]), f1size),
      ...utils$2.bigInt2BytesLE(toMontgomery(G2gen[2][0]), f1size),
      ...utils$2.bigInt2BytesLE(toMontgomery(G2gen[2][1]), f1size)
    ]
  );
  const G2zero = [
    [
      0n,
      0n
    ],
    [
      1n,
      0n
    ],
    [
      0n,
      0n
    ]
  ];
  const pG2zero = module.alloc(
    [
      ...utils$2.bigInt2BytesLE(toMontgomery(G2zero[0][0]), f1size),
      ...utils$2.bigInt2BytesLE(toMontgomery(G2zero[0][1]), f1size),
      ...utils$2.bigInt2BytesLE(toMontgomery(G2zero[1][0]), f1size),
      ...utils$2.bigInt2BytesLE(toMontgomery(G2zero[1][1]), f1size),
      ...utils$2.bigInt2BytesLE(toMontgomery(G2zero[2][0]), f1size),
      ...utils$2.bigInt2BytesLE(toMontgomery(G2zero[2][1]), f1size)
    ]
  );
  const pOneT = module.alloc([
    ...utils$2.bigInt2BytesLE(toMontgomery(1), f1size),
    ...utils$2.bigInt2BytesLE(toMontgomery(0), f1size),
    ...utils$2.bigInt2BytesLE(toMontgomery(0), f1size),
    ...utils$2.bigInt2BytesLE(toMontgomery(0), f1size),
    ...utils$2.bigInt2BytesLE(toMontgomery(0), f1size),
    ...utils$2.bigInt2BytesLE(toMontgomery(0), f1size),
    ...utils$2.bigInt2BytesLE(toMontgomery(0), f1size),
    ...utils$2.bigInt2BytesLE(toMontgomery(0), f1size),
    ...utils$2.bigInt2BytesLE(toMontgomery(0), f1size),
    ...utils$2.bigInt2BytesLE(toMontgomery(0), f1size),
    ...utils$2.bigInt2BytesLE(toMontgomery(0), f1size),
    ...utils$2.bigInt2BytesLE(toMontgomery(0), f1size)
  ]);
  const pNonResidueF6 = module.alloc([
    ...utils$2.bigInt2BytesLE(toMontgomery(9), f1size),
    ...utils$2.bigInt2BytesLE(toMontgomery(1), f1size)
  ]);
  const pTwoInv = module.alloc([
    ...utils$2.bigInt2BytesLE(toMontgomery(modInv(2n, q)), f1size),
    ...utils$2.bigInt2BytesLE(0n, f1size)
  ]);
  const pAltBn128Twist = pNonResidueF6;
  const pTwistCoefB = module.alloc([
    ...utils$2.bigInt2BytesLE(toMontgomery(19485874751759354771024239261021720505790618469301721065564631296452457478373n), f1size),
    ...utils$2.bigInt2BytesLE(toMontgomery(266929791119991161246907387137283842545076965332900288569378510910307636690n), f1size)
  ]);
  function build_mulNR6() {
    const f = module.addFunction(prefix + "_mulNR6");
    f.addParam("x", "i32");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    f.addCode(
      c.call(
        f2mPrefix + "_mul",
        c.i32_const(pNonResidueF6),
        c.getLocal("x"),
        c.getLocal("pr")
      )
    );
  }
  build_mulNR6();
  const f6mPrefix = buildF3m$1(module, prefix + "_mulNR6", "f6m", "f2m");
  function build_mulNR12() {
    const f = module.addFunction(prefix + "_mulNR12");
    f.addParam("x", "i32");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    f.addCode(
      c.call(
        f2mPrefix + "_mul",
        c.i32_const(pNonResidueF6),
        c.i32_add(c.getLocal("x"), c.i32_const(n8 * 4)),
        c.getLocal("pr")
      ),
      c.call(
        f2mPrefix + "_copy",
        c.getLocal("x"),
        c.i32_add(c.getLocal("pr"), c.i32_const(n8 * 2))
      ),
      c.call(
        f2mPrefix + "_copy",
        c.i32_add(c.getLocal("x"), c.i32_const(n8 * 2)),
        c.i32_add(c.getLocal("pr"), c.i32_const(n8 * 4))
      )
    );
  }
  build_mulNR12();
  const ftmPrefix = buildF2m$1(module, prefix + "_mulNR12", "ftm", f6mPrefix);
  const ateLoopCount = 29793968203157093288n;
  const ateLoopBitBytes = bits2(ateLoopCount);
  const pAteLoopBitBytes = module.alloc(ateLoopBitBytes);
  const ateCoefSize = 3 * f2size;
  const ateNDblCoefs = ateLoopBitBytes.length - 1;
  const ateNAddCoefs = ateLoopBitBytes.reduce((acc, b) => acc + (b != 0 ? 1 : 0), 0);
  const ateNCoefs = ateNAddCoefs + ateNDblCoefs + 1;
  const prePSize = 3 * 2 * n8;
  const preQSize = 3 * n8 * 2 + ateNCoefs * ateCoefSize;
  module.modules[prefix] = {
    n64,
    pG1gen,
    pG1zero,
    pG1b,
    pG2gen,
    pG2zero,
    pG2b,
    pq: module.modules["f1m"].pq,
    pr,
    pOneT,
    prePSize,
    preQSize,
    r: r.toString(),
    q: q.toString()
  };
  const finalExpZ = 4965661367192848881n;
  function naf2(n) {
    let E = n;
    const res = [];
    while (E > 0n) {
      if (isOdd$1(E)) {
        const z = 2 - Number(E % 4n);
        res.push(z);
        E = E - BigInt(z);
      } else {
        res.push(0);
      }
      E = E >> 1n;
    }
    return res;
  }
  function bits2(n) {
    let E = n;
    const res = [];
    while (E > 0n) {
      if (isOdd$1(E)) {
        res.push(1);
      } else {
        res.push(0);
      }
      E = E >> 1n;
    }
    return res;
  }
  function buildPrepareG1() {
    const f = module.addFunction(prefix + "_prepareG1");
    f.addParam("pP", "i32");
    f.addParam("ppreP", "i32");
    const c = f.getCodeBuilder();
    f.addCode(
      c.call(g1mPrefix + "_normalize", c.getLocal("pP"), c.getLocal("ppreP"))
      // TODO Remove if already in affine
    );
  }
  function buildPrepAddStep() {
    const f = module.addFunction(prefix + "_prepAddStep");
    f.addParam("pQ", "i32");
    f.addParam("pR", "i32");
    f.addParam("pCoef", "i32");
    const c = f.getCodeBuilder();
    const X2 = c.getLocal("pQ");
    const Y2 = c.i32_add(c.getLocal("pQ"), c.i32_const(f2size));
    const X1 = c.getLocal("pR");
    const Y1 = c.i32_add(c.getLocal("pR"), c.i32_const(f2size));
    const Z1 = c.i32_add(c.getLocal("pR"), c.i32_const(2 * f2size));
    const ELL_0 = c.getLocal("pCoef");
    const ELL_VW = c.i32_add(c.getLocal("pCoef"), c.i32_const(f2size));
    const ELL_VV = c.i32_add(c.getLocal("pCoef"), c.i32_const(2 * f2size));
    const D = ELL_VW;
    const E = c.i32_const(module.alloc(f2size));
    const F = c.i32_const(module.alloc(f2size));
    const G = c.i32_const(module.alloc(f2size));
    const H = c.i32_const(module.alloc(f2size));
    const I = c.i32_const(module.alloc(f2size));
    const J = c.i32_const(module.alloc(f2size));
    const AUX = c.i32_const(module.alloc(f2size));
    f.addCode(
      // D = X1 - X2*Z1
      c.call(f2mPrefix + "_mul", X2, Z1, D),
      c.call(f2mPrefix + "_sub", X1, D, D),
      // E = Y1 - Y2*Z1
      c.call(f2mPrefix + "_mul", Y2, Z1, E),
      c.call(f2mPrefix + "_sub", Y1, E, E),
      // F = D^2
      c.call(f2mPrefix + "_square", D, F),
      // G = E^2
      c.call(f2mPrefix + "_square", E, G),
      // H = D*F
      c.call(f2mPrefix + "_mul", D, F, H),
      // I = X1 * F
      c.call(f2mPrefix + "_mul", X1, F, I),
      // J = H + Z1*G - (I+I)
      c.call(f2mPrefix + "_add", I, I, AUX),
      c.call(f2mPrefix + "_mul", Z1, G, J),
      c.call(f2mPrefix + "_add", H, J, J),
      c.call(f2mPrefix + "_sub", J, AUX, J),
      // X3 (X1) = D*J
      c.call(f2mPrefix + "_mul", D, J, X1),
      // Y3 (Y1) = E*(I-J)-(H*Y1)
      c.call(f2mPrefix + "_mul", H, Y1, Y1),
      c.call(f2mPrefix + "_sub", I, J, AUX),
      c.call(f2mPrefix + "_mul", E, AUX, AUX),
      c.call(f2mPrefix + "_sub", AUX, Y1, Y1),
      // Z3 (Z1) = Z1*H
      c.call(f2mPrefix + "_mul", Z1, H, Z1),
      // ell_0 = xi * (E * X2 - D * Y2)
      c.call(f2mPrefix + "_mul", D, Y2, AUX),
      c.call(f2mPrefix + "_mul", E, X2, ELL_0),
      c.call(f2mPrefix + "_sub", ELL_0, AUX, ELL_0),
      c.call(f2mPrefix + "_mul", ELL_0, c.i32_const(pAltBn128Twist), ELL_0),
      // ell_VV = - E (later: * xP)
      c.call(f2mPrefix + "_neg", E, ELL_VV)
      // ell_VW = D (later: * yP    )
      // Already assigned
    );
  }
  function buildPrepDoubleStep() {
    const f = module.addFunction(prefix + "_prepDblStep");
    f.addParam("pR", "i32");
    f.addParam("pCoef", "i32");
    const c = f.getCodeBuilder();
    const X1 = c.getLocal("pR");
    const Y1 = c.i32_add(c.getLocal("pR"), c.i32_const(f2size));
    const Z1 = c.i32_add(c.getLocal("pR"), c.i32_const(2 * f2size));
    const ELL_0 = c.getLocal("pCoef");
    const ELL_VW = c.i32_add(c.getLocal("pCoef"), c.i32_const(f2size));
    const ELL_VV = c.i32_add(c.getLocal("pCoef"), c.i32_const(2 * f2size));
    const A = c.i32_const(module.alloc(f2size));
    const B = c.i32_const(module.alloc(f2size));
    const C = c.i32_const(module.alloc(f2size));
    const D = c.i32_const(module.alloc(f2size));
    const E = c.i32_const(module.alloc(f2size));
    const F = c.i32_const(module.alloc(f2size));
    const G = c.i32_const(module.alloc(f2size));
    const H = c.i32_const(module.alloc(f2size));
    const I = c.i32_const(module.alloc(f2size));
    const J = c.i32_const(module.alloc(f2size));
    const E2 = c.i32_const(module.alloc(f2size));
    const AUX = c.i32_const(module.alloc(f2size));
    f.addCode(
      // A = X1 * Y1 / 2
      c.call(f2mPrefix + "_mul", Y1, c.i32_const(pTwoInv), A),
      c.call(f2mPrefix + "_mul", X1, A, A),
      // B = Y1^2
      c.call(f2mPrefix + "_square", Y1, B),
      // C = Z1^2
      c.call(f2mPrefix + "_square", Z1, C),
      // D = 3 * C
      c.call(f2mPrefix + "_add", C, C, D),
      c.call(f2mPrefix + "_add", D, C, D),
      // E = twist_b * D
      c.call(f2mPrefix + "_mul", c.i32_const(pTwistCoefB), D, E),
      // F = 3 * E
      c.call(f2mPrefix + "_add", E, E, F),
      c.call(f2mPrefix + "_add", E, F, F),
      // G = (B+F)/2
      c.call(f2mPrefix + "_add", B, F, G),
      c.call(f2mPrefix + "_mul", G, c.i32_const(pTwoInv), G),
      // H = (Y1+Z1)^2-(B+C)
      c.call(f2mPrefix + "_add", B, C, AUX),
      c.call(f2mPrefix + "_add", Y1, Z1, H),
      c.call(f2mPrefix + "_square", H, H),
      c.call(f2mPrefix + "_sub", H, AUX, H),
      // I = E-B
      c.call(f2mPrefix + "_sub", E, B, I),
      // J = X1^2
      c.call(f2mPrefix + "_square", X1, J),
      // E_squared = E^2
      c.call(f2mPrefix + "_square", E, E2),
      // X3 (X1) = A * (B-F)
      c.call(f2mPrefix + "_sub", B, F, AUX),
      c.call(f2mPrefix + "_mul", A, AUX, X1),
      // Y3 (Y1) = G^2 - 3*E^2
      c.call(f2mPrefix + "_add", E2, E2, AUX),
      c.call(f2mPrefix + "_add", E2, AUX, AUX),
      c.call(f2mPrefix + "_square", G, Y1),
      c.call(f2mPrefix + "_sub", Y1, AUX, Y1),
      // Z3 (Z1) = B * H
      c.call(f2mPrefix + "_mul", B, H, Z1),
      // ell_0 = xi * I
      c.call(f2mPrefix + "_mul", c.i32_const(pAltBn128Twist), I, ELL_0),
      // ell_VW = - H (later: * yP)
      c.call(f2mPrefix + "_neg", H, ELL_VW),
      // ell_VV = 3*J (later: * xP)
      c.call(f2mPrefix + "_add", J, J, ELL_VV),
      c.call(f2mPrefix + "_add", J, ELL_VV, ELL_VV)
    );
  }
  function buildMulByQ() {
    const f = module.addFunction(prefix + "_mulByQ");
    f.addParam("p1", "i32");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    const x = c.getLocal("p1");
    const y = c.i32_add(c.getLocal("p1"), c.i32_const(f2size));
    const z = c.i32_add(c.getLocal("p1"), c.i32_const(f2size * 2));
    const x3 = c.getLocal("pr");
    const y3 = c.i32_add(c.getLocal("pr"), c.i32_const(f2size));
    const z3 = c.i32_add(c.getLocal("pr"), c.i32_const(f2size * 2));
    const MulByQX = c.i32_const(module.alloc([
      ...utils$2.bigInt2BytesLE(toMontgomery("21575463638280843010398324269430826099269044274347216827212613867836435027261"), f1size),
      ...utils$2.bigInt2BytesLE(toMontgomery("10307601595873709700152284273816112264069230130616436755625194854815875713954"), f1size)
    ]));
    const MulByQY = c.i32_const(module.alloc([
      ...utils$2.bigInt2BytesLE(toMontgomery("2821565182194536844548159561693502659359617185244120367078079554186484126554"), f1size),
      ...utils$2.bigInt2BytesLE(toMontgomery("3505843767911556378687030309984248845540243509899259641013678093033130930403"), f1size)
    ]));
    f.addCode(
      // The frobeniusMap(1) in this field, is the conjugate
      c.call(f2mPrefix + "_conjugate", x, x3),
      c.call(f2mPrefix + "_mul", MulByQX, x3, x3),
      c.call(f2mPrefix + "_conjugate", y, y3),
      c.call(f2mPrefix + "_mul", MulByQY, y3, y3),
      c.call(f2mPrefix + "_conjugate", z, z3)
    );
  }
  function buildPrepareG2() {
    buildMulByQ();
    const f = module.addFunction(prefix + "_prepareG2");
    f.addParam("pQ", "i32");
    f.addParam("ppreQ", "i32");
    f.addLocal("pCoef", "i32");
    f.addLocal("i", "i32");
    const c = f.getCodeBuilder();
    const QX = c.getLocal("pQ");
    const pR = module.alloc(f2size * 3);
    const R = c.i32_const(pR);
    const RX = c.i32_const(pR);
    const RY = c.i32_const(pR + f2size);
    const RZ = c.i32_const(pR + 2 * f2size);
    const cQX = c.i32_add(c.getLocal("ppreQ"), c.i32_const(0));
    const cQY = c.i32_add(c.getLocal("ppreQ"), c.i32_const(f2size));
    const pQ1 = module.alloc(f2size * 3);
    const Q1 = c.i32_const(pQ1);
    const pQ2 = module.alloc(f2size * 3);
    const Q2 = c.i32_const(pQ2);
    const Q2Y = c.i32_const(pQ2 + f2size);
    f.addCode(
      c.call(g2mPrefix + "_normalize", QX, cQX),
      // TODO Remove if already in affine
      c.call(f2mPrefix + "_copy", cQX, RX),
      c.call(f2mPrefix + "_copy", cQY, RY),
      c.call(f2mPrefix + "_one", RZ)
    );
    f.addCode(
      c.setLocal("pCoef", c.i32_add(c.getLocal("ppreQ"), c.i32_const(f2size * 3))),
      c.setLocal("i", c.i32_const(ateLoopBitBytes.length - 2)),
      c.block(c.loop(
        c.call(prefix + "_prepDblStep", R, c.getLocal("pCoef")),
        c.setLocal("pCoef", c.i32_add(c.getLocal("pCoef"), c.i32_const(ateCoefSize))),
        c.if(
          c.i32_load8_s(c.getLocal("i"), pAteLoopBitBytes),
          [
            ...c.call(prefix + "_prepAddStep", cQX, R, c.getLocal("pCoef")),
            ...c.setLocal("pCoef", c.i32_add(c.getLocal("pCoef"), c.i32_const(ateCoefSize)))
          ]
        ),
        c.br_if(1, c.i32_eqz(c.getLocal("i"))),
        c.setLocal("i", c.i32_sub(c.getLocal("i"), c.i32_const(1))),
        c.br(0)
      ))
    );
    f.addCode(
      c.call(prefix + "_mulByQ", cQX, Q1),
      c.call(prefix + "_mulByQ", Q1, Q2)
    );
    f.addCode(
      c.call(f2mPrefix + "_neg", Q2Y, Q2Y),
      c.call(prefix + "_prepAddStep", Q1, R, c.getLocal("pCoef")),
      c.setLocal("pCoef", c.i32_add(c.getLocal("pCoef"), c.i32_const(ateCoefSize))),
      c.call(prefix + "_prepAddStep", Q2, R, c.getLocal("pCoef")),
      c.setLocal("pCoef", c.i32_add(c.getLocal("pCoef"), c.i32_const(ateCoefSize)))
    );
  }
  function buildMulBy024Old() {
    const f = module.addFunction(prefix + "__mulBy024Old");
    f.addParam("pEll0", "i32");
    f.addParam("pEllVW", "i32");
    f.addParam("pEllVV", "i32");
    f.addParam("pR", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("pEll0");
    const x2 = c.getLocal("pEllVV");
    const x4 = c.getLocal("pEllVW");
    const z0 = c.getLocal("pR");
    const pAUX12 = module.alloc(ftsize);
    const AUX12 = c.i32_const(pAUX12);
    const AUX12_0 = c.i32_const(pAUX12);
    const AUX12_2 = c.i32_const(pAUX12 + f2size);
    const AUX12_4 = c.i32_const(pAUX12 + f2size * 2);
    const AUX12_6 = c.i32_const(pAUX12 + f2size * 3);
    const AUX12_8 = c.i32_const(pAUX12 + f2size * 4);
    const AUX12_10 = c.i32_const(pAUX12 + f2size * 5);
    f.addCode(
      c.call(f2mPrefix + "_copy", x0, AUX12_0),
      c.call(f2mPrefix + "_zero", AUX12_2),
      c.call(f2mPrefix + "_copy", x2, AUX12_4),
      c.call(f2mPrefix + "_zero", AUX12_6),
      c.call(f2mPrefix + "_copy", x4, AUX12_8),
      c.call(f2mPrefix + "_zero", AUX12_10),
      c.call(ftmPrefix + "_mul", AUX12, z0, z0)
    );
  }
  function buildMulBy024() {
    const f = module.addFunction(prefix + "__mulBy024");
    f.addParam("pEll0", "i32");
    f.addParam("pEllVW", "i32");
    f.addParam("pEllVV", "i32");
    f.addParam("pR", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("pEll0");
    const x2 = c.getLocal("pEllVV");
    const x4 = c.getLocal("pEllVW");
    const z0 = c.getLocal("pR");
    const z1 = c.i32_add(c.getLocal("pR"), c.i32_const(2 * n8));
    const z2 = c.i32_add(c.getLocal("pR"), c.i32_const(4 * n8));
    const z3 = c.i32_add(c.getLocal("pR"), c.i32_const(6 * n8));
    const z4 = c.i32_add(c.getLocal("pR"), c.i32_const(8 * n8));
    const z5 = c.i32_add(c.getLocal("pR"), c.i32_const(10 * n8));
    const t0 = c.i32_const(module.alloc(f2size));
    const t1 = c.i32_const(module.alloc(f2size));
    const t2 = c.i32_const(module.alloc(f2size));
    const s0 = c.i32_const(module.alloc(f2size));
    const T3 = c.i32_const(module.alloc(f2size));
    const T4 = c.i32_const(module.alloc(f2size));
    const D0 = c.i32_const(module.alloc(f2size));
    const D2 = c.i32_const(module.alloc(f2size));
    const D4 = c.i32_const(module.alloc(f2size));
    const S1 = c.i32_const(module.alloc(f2size));
    const AUX = c.i32_const(module.alloc(f2size));
    f.addCode(
      // D0 = z0 * x0;
      c.call(f2mPrefix + "_mul", z0, x0, D0),
      // D2 = z2 * x2;
      c.call(f2mPrefix + "_mul", z2, x2, D2),
      // D4 = z4 * x4;
      c.call(f2mPrefix + "_mul", z4, x4, D4),
      // t2 = z0 + z4;
      c.call(f2mPrefix + "_add", z0, z4, t2),
      // t1 = z0 + z2;
      c.call(f2mPrefix + "_add", z0, z2, t1),
      // s0 = z1 + z3 + z5;
      c.call(f2mPrefix + "_add", z1, z3, s0),
      c.call(f2mPrefix + "_add", s0, z5, s0),
      // For z.a_.a_ = z0.
      // S1 = z1 * x2;
      c.call(f2mPrefix + "_mul", z1, x2, S1),
      // T3 = S1 + D4;
      c.call(f2mPrefix + "_add", S1, D4, T3),
      // T4 = my_Fp6::non_residue * T3 + D0;
      c.call(f2mPrefix + "_mul", c.i32_const(pNonResidueF6), T3, T4),
      c.call(f2mPrefix + "_add", T4, D0, z0),
      // z0 = T4;
      // For z.a_.b_ = z1
      // T3 = z5 * x4;
      c.call(f2mPrefix + "_mul", z5, x4, T3),
      // S1 = S1 + T3;
      c.call(f2mPrefix + "_add", S1, T3, S1),
      // T3 = T3 + D2;
      c.call(f2mPrefix + "_add", T3, D2, T3),
      // T4 = my_Fp6::non_residue * T3;
      c.call(f2mPrefix + "_mul", c.i32_const(pNonResidueF6), T3, T4),
      // T3 = z1 * x0;
      c.call(f2mPrefix + "_mul", z1, x0, T3),
      // S1 = S1 + T3;
      c.call(f2mPrefix + "_add", S1, T3, S1),
      // T4 = T4 + T3;
      c.call(f2mPrefix + "_add", T4, T3, z1),
      // z1 = T4;
      // For z.a_.c_ = z2
      // t0 = x0 + x2;
      c.call(f2mPrefix + "_add", x0, x2, t0),
      // T3 = t1 * t0 - D0 - D2;
      c.call(f2mPrefix + "_mul", t1, t0, T3),
      c.call(f2mPrefix + "_add", D0, D2, AUX),
      c.call(f2mPrefix + "_sub", T3, AUX, T3),
      // T4 = z3 * x4;
      c.call(f2mPrefix + "_mul", z3, x4, T4),
      // S1 = S1 + T4;
      c.call(f2mPrefix + "_add", S1, T4, S1),
      // For z.b_.a_ = z3 (z3 needs z2)
      // t0 = z2 + z4;
      c.call(f2mPrefix + "_add", z2, z4, t0),
      // T3 = T3 + T4;
      // z2 = T3;
      c.call(f2mPrefix + "_add", T3, T4, z2),
      // t1 = x2 + x4;
      c.call(f2mPrefix + "_add", x2, x4, t1),
      // T3 = t0 * t1 - D2 - D4;
      c.call(f2mPrefix + "_mul", t1, t0, T3),
      c.call(f2mPrefix + "_add", D2, D4, AUX),
      c.call(f2mPrefix + "_sub", T3, AUX, T3),
      // T4 = my_Fp6::non_residue * T3;
      c.call(f2mPrefix + "_mul", c.i32_const(pNonResidueF6), T3, T4),
      // T3 = z3 * x0;
      c.call(f2mPrefix + "_mul", z3, x0, T3),
      // S1 = S1 + T3;
      c.call(f2mPrefix + "_add", S1, T3, S1),
      // T4 = T4 + T3;
      c.call(f2mPrefix + "_add", T4, T3, z3),
      // z3 = T4;
      // For z.b_.b_ = z4
      // T3 = z5 * x2;
      c.call(f2mPrefix + "_mul", z5, x2, T3),
      // S1 = S1 + T3;
      c.call(f2mPrefix + "_add", S1, T3, S1),
      // T4 = my_Fp6::non_residue * T3;
      c.call(f2mPrefix + "_mul", c.i32_const(pNonResidueF6), T3, T4),
      // t0 = x0 + x4;
      c.call(f2mPrefix + "_add", x0, x4, t0),
      // T3 = t2 * t0 - D0 - D4;
      c.call(f2mPrefix + "_mul", t2, t0, T3),
      c.call(f2mPrefix + "_add", D0, D4, AUX),
      c.call(f2mPrefix + "_sub", T3, AUX, T3),
      // T4 = T4 + T3;
      c.call(f2mPrefix + "_add", T4, T3, z4),
      // z4 = T4;
      // For z.b_.c_ = z5.
      // t0 = x0 + x2 + x4;
      c.call(f2mPrefix + "_add", x0, x2, t0),
      c.call(f2mPrefix + "_add", t0, x4, t0),
      // T3 = s0 * t0 - S1;
      c.call(f2mPrefix + "_mul", s0, t0, T3),
      c.call(f2mPrefix + "_sub", T3, S1, z5)
      // z5 = T3;
    );
  }
  function buildMillerLoop() {
    const f = module.addFunction(prefix + "_millerLoop");
    f.addParam("ppreP", "i32");
    f.addParam("ppreQ", "i32");
    f.addParam("r", "i32");
    f.addLocal("pCoef", "i32");
    f.addLocal("i", "i32");
    const c = f.getCodeBuilder();
    const preP_PX = c.getLocal("ppreP");
    const preP_PY = c.i32_add(c.getLocal("ppreP"), c.i32_const(f1size));
    const ELL_0 = c.getLocal("pCoef");
    const ELL_VW = c.i32_add(c.getLocal("pCoef"), c.i32_const(f2size));
    const ELL_VV = c.i32_add(c.getLocal("pCoef"), c.i32_const(2 * f2size));
    const pVW = module.alloc(f2size);
    const VW = c.i32_const(pVW);
    const pVV = module.alloc(f2size);
    const VV = c.i32_const(pVV);
    const F = c.getLocal("r");
    f.addCode(
      c.call(ftmPrefix + "_one", F),
      c.setLocal("pCoef", c.i32_add(c.getLocal("ppreQ"), c.i32_const(f2size * 3))),
      c.setLocal("i", c.i32_const(ateLoopBitBytes.length - 2)),
      c.block(c.loop(
        c.call(ftmPrefix + "_square", F, F),
        c.call(f2mPrefix + "_mul1", ELL_VW, preP_PY, VW),
        c.call(f2mPrefix + "_mul1", ELL_VV, preP_PX, VV),
        c.call(prefix + "__mulBy024", ELL_0, VW, VV, F),
        c.setLocal("pCoef", c.i32_add(c.getLocal("pCoef"), c.i32_const(ateCoefSize))),
        c.if(
          c.i32_load8_s(c.getLocal("i"), pAteLoopBitBytes),
          [
            ...c.call(f2mPrefix + "_mul1", ELL_VW, preP_PY, VW),
            ...c.call(f2mPrefix + "_mul1", ELL_VV, preP_PX, VV),
            ...c.call(prefix + "__mulBy024", ELL_0, VW, VV, F),
            ...c.setLocal("pCoef", c.i32_add(c.getLocal("pCoef"), c.i32_const(ateCoefSize)))
          ]
        ),
        c.br_if(1, c.i32_eqz(c.getLocal("i"))),
        c.setLocal("i", c.i32_sub(c.getLocal("i"), c.i32_const(1))),
        c.br(0)
      ))
    );
    f.addCode(
      c.call(f2mPrefix + "_mul1", ELL_VW, preP_PY, VW),
      c.call(f2mPrefix + "_mul1", ELL_VV, preP_PX, VV),
      c.call(prefix + "__mulBy024", ELL_0, VW, VV, F),
      c.setLocal("pCoef", c.i32_add(c.getLocal("pCoef"), c.i32_const(ateCoefSize))),
      c.call(f2mPrefix + "_mul1", ELL_VW, preP_PY, VW),
      c.call(f2mPrefix + "_mul1", ELL_VV, preP_PX, VV),
      c.call(prefix + "__mulBy024", ELL_0, VW, VV, F),
      c.setLocal("pCoef", c.i32_add(c.getLocal("pCoef"), c.i32_const(ateCoefSize)))
    );
  }
  function buildFrobeniusMap(n) {
    const F12 = [
      [
        [1n, 0n],
        [1n, 0n],
        [1n, 0n],
        [1n, 0n],
        [1n, 0n],
        [1n, 0n],
        [1n, 0n],
        [1n, 0n],
        [1n, 0n],
        [1n, 0n],
        [1n, 0n],
        [1n, 0n]
      ],
      [
        [1n, 0n],
        [8376118865763821496583973867626364092589906065868298776909617916018768340080n, 16469823323077808223889137241176536799009286646108169935659301613961712198316n],
        [21888242871839275220042445260109153167277707414472061641714758635765020556617n, 0n],
        [11697423496358154304825782922584725312912383441159505038794027105778954184319n, 303847389135065887422783454877609941456349188919719272345083954437860409601n],
        [21888242871839275220042445260109153167277707414472061641714758635765020556616n, 0n],
        [3321304630594332808241809054958361220322477375291206261884409189760185844239n, 5722266937896532885780051958958348231143373700109372999374820235121374419868n],
        [21888242871839275222246405745257275088696311157297823662689037894645226208582n, 0n],
        [13512124006075453725662431877630910996106405091429524885779419978626457868503n, 5418419548761466998357268504080738289687024511189653727029736280683514010267n],
        [2203960485148121921418603742825762020974279258880205651966n, 0n],
        [10190819375481120917420622822672549775783927716138318623895010788866272024264n, 21584395482704209334823622290379665147239961968378104390343953940207365798982n],
        [2203960485148121921418603742825762020974279258880205651967n, 0n],
        [18566938241244942414004596690298913868373833782006617400804628704885040364344n, 16165975933942742336466353786298926857552937457188450663314217659523851788715n]
      ]
    ];
    const F6 = [
      [
        [1n, 0n],
        [1n, 0n],
        [1n, 0n],
        [1n, 0n],
        [1n, 0n],
        [1n, 0n]
      ],
      [
        [1n, 0n],
        [21575463638280843010398324269430826099269044274347216827212613867836435027261n, 10307601595873709700152284273816112264069230130616436755625194854815875713954n],
        [21888242871839275220042445260109153167277707414472061641714758635765020556616n, 0n],
        [3772000881919853776433695186713858239009073593817195771773381919316419345261n, 2236595495967245188281701248203181795121068902605861227855261137820944008926n],
        [2203960485148121921418603742825762020974279258880205651966n, 0n],
        [18429021223477853657660792034369865839114504446431234726392080002137598044644n, 9344045779998320333812420223237981029506012124075525679208581902008406485703n]
      ],
      [
        [1n, 0n],
        [2581911344467009335267311115468803099551665605076196740867805258568234346338n, 19937756971775647987995932169929341994314640652964949448313374472400716661030n],
        [2203960485148121921418603742825762020974279258880205651966n, 0n],
        [5324479202449903542726783395506214481928257762400643279780343368557297135718n, 16208900380737693084919495127334387981393726419856888799917914180988844123039n],
        [21888242871839275220042445260109153167277707414472061641714758635765020556616n, 0n],
        [13981852324922362344252311234282257507216387789820983642040889267519694726527n, 7629828391165209371577384193250820201684255241773809077146787135900891633097n]
      ]
    ];
    const f = module.addFunction(prefix + "__frobeniusMap" + n);
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    for (let i = 0; i < 6; i++) {
      const X = i == 0 ? c.getLocal("x") : c.i32_add(c.getLocal("x"), c.i32_const(i * f2size));
      const Xc0 = X;
      const Xc1 = c.i32_add(c.getLocal("x"), c.i32_const(i * f2size + f1size));
      const R = i == 0 ? c.getLocal("r") : c.i32_add(c.getLocal("r"), c.i32_const(i * f2size));
      const Rc0 = R;
      const Rc1 = c.i32_add(c.getLocal("r"), c.i32_const(i * f2size + f1size));
      const coef = mul2(F12[Math.floor(i / 3)][n % 12], F6[i % 3][n % 6]);
      const pCoef = module.alloc([
        ...utils$2.bigInt2BytesLE(toMontgomery(coef[0]), 32),
        ...utils$2.bigInt2BytesLE(toMontgomery(coef[1]), 32)
      ]);
      if (n % 2 == 1) {
        f.addCode(
          c.call(f1mPrefix + "_copy", Xc0, Rc0),
          c.call(f1mPrefix + "_neg", Xc1, Rc1),
          c.call(f2mPrefix + "_mul", R, c.i32_const(pCoef), R)
        );
      } else {
        f.addCode(c.call(f2mPrefix + "_mul", X, c.i32_const(pCoef), R));
      }
    }
    function mul2(a, b) {
      const ac0 = BigInt(a[0]);
      const ac1 = BigInt(a[1]);
      const bc0 = BigInt(b[0]);
      const bc1 = BigInt(b[1]);
      const res = [
        (ac0 * bc0 - ac1 * bc1) % q,
        (ac0 * bc1 + ac1 * bc0) % q
      ];
      if (isNegative$2(res[0])) res[0] = res[0] + q;
      return res;
    }
  }
  function buildFinalExponentiationFirstChunk() {
    const f = module.addFunction(prefix + "__finalExponentiationFirstChunk");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const elt = c.getLocal("x");
    const eltC0 = elt;
    const eltC1 = c.i32_add(elt, c.i32_const(n8 * 6));
    const r2 = c.getLocal("r");
    const pA = module.alloc(ftsize);
    const A = c.i32_const(pA);
    const Ac0 = A;
    const Ac1 = c.i32_const(pA + n8 * 6);
    const B = c.i32_const(module.alloc(ftsize));
    const C = c.i32_const(module.alloc(ftsize));
    const D = c.i32_const(module.alloc(ftsize));
    f.addCode(
      // const alt_bn128_Fq12 A = alt_bn128_Fq12(elt.c0,-elt.c1);
      c.call(f6mPrefix + "_copy", eltC0, Ac0),
      c.call(f6mPrefix + "_neg", eltC1, Ac1),
      // const alt_bn128_Fq12 B = elt.inverse();
      c.call(ftmPrefix + "_inverse", elt, B),
      // const alt_bn128_Fq12 C = A * B;
      c.call(ftmPrefix + "_mul", A, B, C),
      // const alt_bn128_Fq12 D = C.Frobenius_map(2);
      c.call(prefix + "__frobeniusMap2", C, D),
      // const alt_bn128_Fq12 result = D * C;
      c.call(ftmPrefix + "_mul", C, D, r2)
    );
  }
  function buildCyclotomicSquare() {
    const f = module.addFunction(prefix + "__cyclotomicSquare");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x4 = c.i32_add(c.getLocal("x"), c.i32_const(f2size));
    const x3 = c.i32_add(c.getLocal("x"), c.i32_const(2 * f2size));
    const x2 = c.i32_add(c.getLocal("x"), c.i32_const(3 * f2size));
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(4 * f2size));
    const x5 = c.i32_add(c.getLocal("x"), c.i32_const(5 * f2size));
    const r0 = c.getLocal("r");
    const r4 = c.i32_add(c.getLocal("r"), c.i32_const(f2size));
    const r3 = c.i32_add(c.getLocal("r"), c.i32_const(2 * f2size));
    const r2 = c.i32_add(c.getLocal("r"), c.i32_const(3 * f2size));
    const r1 = c.i32_add(c.getLocal("r"), c.i32_const(4 * f2size));
    const r5 = c.i32_add(c.getLocal("r"), c.i32_const(5 * f2size));
    const t0 = c.i32_const(module.alloc(f2size));
    const t1 = c.i32_const(module.alloc(f2size));
    const t2 = c.i32_const(module.alloc(f2size));
    const t3 = c.i32_const(module.alloc(f2size));
    const t4 = c.i32_const(module.alloc(f2size));
    const t5 = c.i32_const(module.alloc(f2size));
    const tmp = c.i32_const(module.alloc(f2size));
    const AUX = c.i32_const(module.alloc(f2size));
    f.addCode(
      //    // t0 + t1*y = (z0 + z1*y)^2 = a^2
      //    tmp = z0 * z1;
      //    t0 = (z0 + z1) * (z0 + my_Fp6::non_residue * z1) - tmp - my_Fp6::non_residue * tmp;
      //    t1 = tmp + tmp;
      c.call(f2mPrefix + "_mul", x0, x1, tmp),
      c.call(f2mPrefix + "_mul", x1, c.i32_const(pNonResidueF6), t0),
      c.call(f2mPrefix + "_add", x0, t0, t0),
      c.call(f2mPrefix + "_add", x0, x1, AUX),
      c.call(f2mPrefix + "_mul", AUX, t0, t0),
      c.call(f2mPrefix + "_mul", c.i32_const(pNonResidueF6), tmp, AUX),
      c.call(f2mPrefix + "_add", tmp, AUX, AUX),
      c.call(f2mPrefix + "_sub", t0, AUX, t0),
      c.call(f2mPrefix + "_add", tmp, tmp, t1),
      //  // t2 + t3*y = (z2 + z3*y)^2 = b^2
      //  tmp = z2 * z3;
      //  t2 = (z2 + z3) * (z2 + my_Fp6::non_residue * z3) - tmp - my_Fp6::non_residue * tmp;
      //  t3 = tmp + tmp;
      c.call(f2mPrefix + "_mul", x2, x3, tmp),
      c.call(f2mPrefix + "_mul", x3, c.i32_const(pNonResidueF6), t2),
      c.call(f2mPrefix + "_add", x2, t2, t2),
      c.call(f2mPrefix + "_add", x2, x3, AUX),
      c.call(f2mPrefix + "_mul", AUX, t2, t2),
      c.call(f2mPrefix + "_mul", c.i32_const(pNonResidueF6), tmp, AUX),
      c.call(f2mPrefix + "_add", tmp, AUX, AUX),
      c.call(f2mPrefix + "_sub", t2, AUX, t2),
      c.call(f2mPrefix + "_add", tmp, tmp, t3),
      //  // t4 + t5*y = (z4 + z5*y)^2 = c^2
      //  tmp = z4 * z5;
      //  t4 = (z4 + z5) * (z4 + my_Fp6::non_residue * z5) - tmp - my_Fp6::non_residue * tmp;
      //  t5 = tmp + tmp;
      c.call(f2mPrefix + "_mul", x4, x5, tmp),
      c.call(f2mPrefix + "_mul", x5, c.i32_const(pNonResidueF6), t4),
      c.call(f2mPrefix + "_add", x4, t4, t4),
      c.call(f2mPrefix + "_add", x4, x5, AUX),
      c.call(f2mPrefix + "_mul", AUX, t4, t4),
      c.call(f2mPrefix + "_mul", c.i32_const(pNonResidueF6), tmp, AUX),
      c.call(f2mPrefix + "_add", tmp, AUX, AUX),
      c.call(f2mPrefix + "_sub", t4, AUX, t4),
      c.call(f2mPrefix + "_add", tmp, tmp, t5),
      // For A
      // z0 = 3 * t0 - 2 * z0
      c.call(f2mPrefix + "_sub", t0, x0, r0),
      c.call(f2mPrefix + "_add", r0, r0, r0),
      c.call(f2mPrefix + "_add", t0, r0, r0),
      // z1 = 3 * t1 + 2 * z1
      c.call(f2mPrefix + "_add", t1, x1, r1),
      c.call(f2mPrefix + "_add", r1, r1, r1),
      c.call(f2mPrefix + "_add", t1, r1, r1),
      // For B
      // z2 = 3 * (xi * t5) + 2 * z2
      c.call(f2mPrefix + "_mul", t5, c.i32_const(pAltBn128Twist), AUX),
      c.call(f2mPrefix + "_add", AUX, x2, r2),
      c.call(f2mPrefix + "_add", r2, r2, r2),
      c.call(f2mPrefix + "_add", AUX, r2, r2),
      // z3 = 3 * t4 - 2 * z3
      c.call(f2mPrefix + "_sub", t4, x3, r3),
      c.call(f2mPrefix + "_add", r3, r3, r3),
      c.call(f2mPrefix + "_add", t4, r3, r3),
      // For C
      // z4 = 3 * t2 - 2 * z4
      c.call(f2mPrefix + "_sub", t2, x4, r4),
      c.call(f2mPrefix + "_add", r4, r4, r4),
      c.call(f2mPrefix + "_add", t2, r4, r4),
      // z5 = 3 * t3 + 2 * z5
      c.call(f2mPrefix + "_add", t3, x5, r5),
      c.call(f2mPrefix + "_add", r5, r5, r5),
      c.call(f2mPrefix + "_add", t3, r5, r5)
    );
  }
  function buildCyclotomicExp(exponent, fnName) {
    const exponentNafBytes = naf2(exponent).map((b) => b == -1 ? 255 : b);
    const pExponentNafBytes = module.alloc(exponentNafBytes);
    const f = module.addFunction(prefix + "__cyclotomicExp_" + fnName);
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    f.addLocal("bit", "i32");
    f.addLocal("i", "i32");
    const c = f.getCodeBuilder();
    const x = c.getLocal("x");
    const res = c.getLocal("r");
    const inverse = c.i32_const(module.alloc(ftsize));
    f.addCode(
      c.call(ftmPrefix + "_conjugate", x, inverse),
      c.call(ftmPrefix + "_one", res),
      c.if(
        c.teeLocal("bit", c.i32_load8_s(c.i32_const(exponentNafBytes.length - 1), pExponentNafBytes)),
        c.if(
          c.i32_eq(
            c.getLocal("bit"),
            c.i32_const(1)
          ),
          c.call(ftmPrefix + "_mul", res, x, res),
          c.call(ftmPrefix + "_mul", res, inverse, res)
        )
      ),
      c.setLocal("i", c.i32_const(exponentNafBytes.length - 2)),
      c.block(c.loop(
        c.call(prefix + "__cyclotomicSquare", res, res),
        c.if(
          c.teeLocal("bit", c.i32_load8_s(c.getLocal("i"), pExponentNafBytes)),
          c.if(
            c.i32_eq(
              c.getLocal("bit"),
              c.i32_const(1)
            ),
            c.call(ftmPrefix + "_mul", res, x, res),
            c.call(ftmPrefix + "_mul", res, inverse, res)
          )
        ),
        c.br_if(1, c.i32_eqz(c.getLocal("i"))),
        c.setLocal("i", c.i32_sub(c.getLocal("i"), c.i32_const(1))),
        c.br(0)
      ))
    );
  }
  function buildFinalExponentiationLastChunk() {
    buildCyclotomicSquare();
    buildCyclotomicExp(finalExpZ, "w0");
    const f = module.addFunction(prefix + "__finalExponentiationLastChunk");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const elt = c.getLocal("x");
    const result = c.getLocal("r");
    const A = c.i32_const(module.alloc(ftsize));
    const B = c.i32_const(module.alloc(ftsize));
    const C = c.i32_const(module.alloc(ftsize));
    const D = c.i32_const(module.alloc(ftsize));
    const E = c.i32_const(module.alloc(ftsize));
    const F = c.i32_const(module.alloc(ftsize));
    const G = c.i32_const(module.alloc(ftsize));
    const H = c.i32_const(module.alloc(ftsize));
    const I = c.i32_const(module.alloc(ftsize));
    const J = c.i32_const(module.alloc(ftsize));
    const K = c.i32_const(module.alloc(ftsize));
    const L = c.i32_const(module.alloc(ftsize));
    const M = c.i32_const(module.alloc(ftsize));
    const N = c.i32_const(module.alloc(ftsize));
    const O = c.i32_const(module.alloc(ftsize));
    const P = c.i32_const(module.alloc(ftsize));
    const Q = c.i32_const(module.alloc(ftsize));
    const R = c.i32_const(module.alloc(ftsize));
    const S = c.i32_const(module.alloc(ftsize));
    const T = c.i32_const(module.alloc(ftsize));
    const U = c.i32_const(module.alloc(ftsize));
    f.addCode(
      // A = exp_by_neg_z(elt)  // = elt^(-z)
      c.call(prefix + "__cyclotomicExp_w0", elt, A),
      c.call(ftmPrefix + "_conjugate", A, A),
      // B = A^2                // = elt^(-2*z)
      c.call(prefix + "__cyclotomicSquare", A, B),
      // C = B^2                // = elt^(-4*z)
      c.call(prefix + "__cyclotomicSquare", B, C),
      // D = C * B              // = elt^(-6*z)
      c.call(ftmPrefix + "_mul", C, B, D),
      // E = exp_by_neg_z(D)    // = elt^(6*z^2)
      c.call(prefix + "__cyclotomicExp_w0", D, E),
      c.call(ftmPrefix + "_conjugate", E, E),
      // F = E^2                // = elt^(12*z^2)
      c.call(prefix + "__cyclotomicSquare", E, F),
      // G = epx_by_neg_z(F)    // = elt^(-12*z^3)
      c.call(prefix + "__cyclotomicExp_w0", F, G),
      c.call(ftmPrefix + "_conjugate", G, G),
      // H = conj(D)            // = elt^(6*z)
      c.call(ftmPrefix + "_conjugate", D, H),
      // I = conj(G)            // = elt^(12*z^3)
      c.call(ftmPrefix + "_conjugate", G, I),
      // J = I * E              // = elt^(12*z^3 + 6*z^2)
      c.call(ftmPrefix + "_mul", I, E, J),
      // K = J * H              // = elt^(12*z^3 + 6*z^2 + 6*z)
      c.call(ftmPrefix + "_mul", J, H, K),
      // L = K * B              // = elt^(12*z^3 + 6*z^2 + 4*z)
      c.call(ftmPrefix + "_mul", K, B, L),
      // M = K * E              // = elt^(12*z^3 + 12*z^2 + 6*z)
      c.call(ftmPrefix + "_mul", K, E, M),
      // N = M * elt            // = elt^(12*z^3 + 12*z^2 + 6*z + 1)
      c.call(ftmPrefix + "_mul", M, elt, N),
      // O = L.Frobenius_map(1) // = elt^(q*(12*z^3 + 6*z^2 + 4*z))
      c.call(prefix + "__frobeniusMap1", L, O),
      // P = O * N              // = elt^(q*(12*z^3 + 6*z^2 + 4*z) * (12*z^3 + 12*z^2 + 6*z + 1))
      c.call(ftmPrefix + "_mul", O, N, P),
      // Q = K.Frobenius_map(2) // = elt^(q^2 * (12*z^3 + 6*z^2 + 6*z))
      c.call(prefix + "__frobeniusMap2", K, Q),
      // R = Q * P              // = elt^(q^2 * (12*z^3 + 6*z^2 + 6*z) + q*(12*z^3 + 6*z^2 + 4*z) * (12*z^3 + 12*z^2 + 6*z + 1))
      c.call(ftmPrefix + "_mul", Q, P, R),
      // S = conj(elt)          // = elt^(-1)
      c.call(ftmPrefix + "_conjugate", elt, S),
      // T = S * L              // = elt^(12*z^3 + 6*z^2 + 4*z - 1)
      c.call(ftmPrefix + "_mul", S, L, T),
      // U = T.Frobenius_map(3) // = elt^(q^3(12*z^3 + 6*z^2 + 4*z - 1))
      c.call(prefix + "__frobeniusMap3", T, U),
      // V = U * R              // = elt^(q^3(12*z^3 + 6*z^2 + 4*z - 1) + q^2 * (12*z^3 + 6*z^2 + 6*z) + q*(12*z^3 + 6*z^2 + 4*z) * (12*z^3 + 12*z^2 + 6*z + 1))
      c.call(ftmPrefix + "_mul", U, R, result)
      // result = V
    );
  }
  function buildFinalExponentiation() {
    buildFinalExponentiationFirstChunk();
    buildFinalExponentiationLastChunk();
    const f = module.addFunction(prefix + "_finalExponentiation");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const elt = c.getLocal("x");
    const result = c.getLocal("r");
    const eltToFirstChunk = c.i32_const(module.alloc(ftsize));
    f.addCode(
      c.call(prefix + "__finalExponentiationFirstChunk", elt, eltToFirstChunk),
      c.call(prefix + "__finalExponentiationLastChunk", eltToFirstChunk, result)
    );
  }
  function buildFinalExponentiationOld() {
    const f = module.addFunction(prefix + "_finalExponentiationOld");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const exponent = 552484233613224096312617126783173147097382103762957654188882734314196910839907541213974502761540629817009608548654680343627701153829446747810907373256841551006201639677726139946029199968412598804882391702273019083653272047566316584365559776493027495458238373902875937659943504873220554161550525926302303331747463515644711876653177129578303191095900909191624817826566688241804408081892785725967931714097716709526092261278071952560171111444072049229123565057483750161460024353346284167282452756217662335528813519139808291170539072125381230815729071544861602750936964829313608137325426383735122175229541155376346436093930287402089517426973178917569713384748081827255472576937471496195752727188261435633271238710131736096299798168852925540549342330775279877006784354801422249722573783561685179618816480037695005515426162362431072245638324744480n;
    const pExponent = module.alloc(utils$2.bigInt2BytesLE(exponent, 352));
    const c = f.getCodeBuilder();
    f.addCode(
      c.call(ftmPrefix + "_exp", c.getLocal("x"), c.i32_const(pExponent), c.i32_const(352), c.getLocal("r"))
    );
  }
  const pPreP = module.alloc(prePSize);
  const pPreQ = module.alloc(preQSize);
  function buildPairingEquation(nPairings) {
    const f = module.addFunction(prefix + "_pairingEq" + nPairings);
    for (let i = 0; i < nPairings; i++) {
      f.addParam("p_" + i, "i32");
      f.addParam("q_" + i, "i32");
    }
    f.addParam("c", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    const resT = c.i32_const(module.alloc(ftsize));
    const auxT = c.i32_const(module.alloc(ftsize));
    f.addCode(c.call(ftmPrefix + "_one", resT));
    for (let i = 0; i < nPairings; i++) {
      f.addCode(c.call(prefix + "_prepareG1", c.getLocal("p_" + i), c.i32_const(pPreP)));
      f.addCode(c.call(prefix + "_prepareG2", c.getLocal("q_" + i), c.i32_const(pPreQ)));
      f.addCode(c.call(prefix + "_millerLoop", c.i32_const(pPreP), c.i32_const(pPreQ), auxT));
      f.addCode(c.call(ftmPrefix + "_mul", resT, auxT, resT));
    }
    f.addCode(c.call(prefix + "_finalExponentiation", resT, resT));
    f.addCode(c.call(ftmPrefix + "_eq", resT, c.getLocal("c")));
  }
  function buildPairing2() {
    const f = module.addFunction(prefix + "_pairing");
    f.addParam("p", "i32");
    f.addParam("q", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const resT = c.i32_const(module.alloc(ftsize));
    f.addCode(c.call(prefix + "_prepareG1", c.getLocal("p"), c.i32_const(pPreP)));
    f.addCode(c.call(prefix + "_prepareG2", c.getLocal("q"), c.i32_const(pPreQ)));
    f.addCode(c.call(prefix + "_millerLoop", c.i32_const(pPreP), c.i32_const(pPreQ), resT));
    f.addCode(c.call(prefix + "_finalExponentiation", resT, c.getLocal("r")));
  }
  buildPrepAddStep();
  buildPrepDoubleStep();
  buildPrepareG1();
  buildPrepareG2();
  buildMulBy024();
  buildMulBy024Old();
  buildMillerLoop();
  for (let i = 0; i < 10; i++) {
    buildFrobeniusMap(i);
    module.exportFunction(prefix + "__frobeniusMap" + i);
  }
  buildFinalExponentiationOld();
  buildFinalExponentiation();
  for (let i = 1; i <= 5; i++) {
    buildPairingEquation(i);
    module.exportFunction(prefix + "_pairingEq" + i);
  }
  buildPairing2();
  module.exportFunction(prefix + "_pairing");
  module.exportFunction(prefix + "_prepareG1");
  module.exportFunction(prefix + "_prepareG2");
  module.exportFunction(prefix + "_millerLoop");
  module.exportFunction(prefix + "_finalExponentiation");
  module.exportFunction(prefix + "_finalExponentiationOld");
  module.exportFunction(prefix + "__mulBy024");
  module.exportFunction(prefix + "__mulBy024Old");
  module.exportFunction(prefix + "__cyclotomicSquare");
  module.exportFunction(prefix + "__cyclotomicExp_w0");
};
var utils$1 = utils$6;
var buildF1m2 = build_f1m;
var buildF12 = build_f1;
var buildF2m2 = build_f2m;
var buildF3m2 = build_f3m;
var buildCurve2 = build_curve_jacobian_a0;
var buildFFT$1 = build_fft;
var buildPol2 = build_pol;
var buildQAP2 = build_qap;
var buildApplyKey2 = build_applykey;
var { bitLength: bitLength$1, isOdd, isNegative: isNegative$1 } = bigint;
var build_bls12381 = function buildBLS12381(module, _prefix) {
  const prefix = _prefix || "bls12381";
  if (module.modules[prefix]) return prefix;
  const q = 0x1a0111ea397fe69a4b1ba7b6434bacd764774b84f38512bf6730d2a0f6b0f6241eabfffeb153ffffb9feffffffffaaabn;
  const r = 0x73eda753299d7d483339d80809a1d80553bda402fffe5bfeffffffff00000001n;
  const n64q = Math.floor((bitLength$1(q - 1n) - 1) / 64) + 1;
  const n8q = n64q * 8;
  const f1size = n8q;
  const f2size = f1size * 2;
  const ftsize = f1size * 12;
  const n64r = Math.floor((bitLength$1(r - 1n) - 1) / 64) + 1;
  const n8r = n64r * 8;
  const frsize = n8r;
  const pr = module.alloc(utils$1.bigInt2BytesLE(r, frsize));
  const f1mPrefix = buildF1m2(module, q, "f1m", "intq");
  buildF12(module, r, "fr", "frm", "intr");
  const pG1b = module.alloc(utils$1.bigInt2BytesLE(toMontgomery(4n), f1size));
  const g1mPrefix = buildCurve2(module, "g1m", "f1m", pG1b);
  buildFFT$1(module, "frm", "frm", "frm", "frm_mul");
  buildPol2(module, "pol", "frm");
  buildQAP2(module, "qap", "frm");
  const f2mPrefix = buildF2m2(module, "f1m_neg", "f2m", "f1m");
  const pG2b = module.alloc([
    ...utils$1.bigInt2BytesLE(toMontgomery(4n), f1size),
    ...utils$1.bigInt2BytesLE(toMontgomery(4n), f1size)
  ]);
  const g2mPrefix = buildCurve2(module, "g2m", "f2m", pG2b);
  function buildGTimesFr(fnName, opMul) {
    const f = module.addFunction(fnName);
    f.addParam("pG", "i32");
    f.addParam("pFr", "i32");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    const AUX = c.i32_const(module.alloc(n8r));
    f.addCode(
      c.call("frm_fromMontgomery", c.getLocal("pFr"), AUX),
      c.call(
        opMul,
        c.getLocal("pG"),
        AUX,
        c.i32_const(n8r),
        c.getLocal("pr")
      )
    );
    module.exportFunction(fnName);
  }
  buildGTimesFr("g1m_timesFr", "g1m_timesScalar");
  buildFFT$1(module, "g1m", "g1m", "frm", "g1m_timesFr");
  buildGTimesFr("g2m_timesFr", "g2m_timesScalar");
  buildFFT$1(module, "g2m", "g2m", "frm", "g2m_timesFr");
  buildGTimesFr("g1m_timesFrAffine", "g1m_timesScalarAffine");
  buildGTimesFr("g2m_timesFrAffine", "g2m_timesScalarAffine");
  buildApplyKey2(module, "frm_batchApplyKey", "fmr", "frm", n8r, n8r, n8r, "frm_mul");
  buildApplyKey2(module, "g1m_batchApplyKey", "g1m", "frm", n8q * 3, n8q * 3, n8r, "g1m_timesFr");
  buildApplyKey2(module, "g1m_batchApplyKeyMixed", "g1m", "frm", n8q * 2, n8q * 3, n8r, "g1m_timesFrAffine");
  buildApplyKey2(module, "g2m_batchApplyKey", "g2m", "frm", n8q * 2 * 3, n8q * 3 * 2, n8r, "g2m_timesFr");
  buildApplyKey2(module, "g2m_batchApplyKeyMixed", "g2m", "frm", n8q * 2 * 2, n8q * 3 * 2, n8r, "g2m_timesFrAffine");
  function toMontgomery(a) {
    return BigInt(a) * (1n << BigInt(f1size * 8)) % q;
  }
  const G1gen = [
    3685416753713387016781088315183077757961620795782546409894578378688607592378376318836054947676345821548104185464507n,
    1339506544944476473020471379941921221584933875938349620426543736416511423956333506472724655353366534992391756441569n,
    1n
  ];
  const pG1gen = module.alloc(
    [
      ...utils$1.bigInt2BytesLE(toMontgomery(G1gen[0]), f1size),
      ...utils$1.bigInt2BytesLE(toMontgomery(G1gen[1]), f1size),
      ...utils$1.bigInt2BytesLE(toMontgomery(G1gen[2]), f1size)
    ]
  );
  const G1zero = [
    0n,
    1n,
    0n
  ];
  const pG1zero = module.alloc(
    [
      ...utils$1.bigInt2BytesLE(toMontgomery(G1zero[0]), f1size),
      ...utils$1.bigInt2BytesLE(toMontgomery(G1zero[1]), f1size),
      ...utils$1.bigInt2BytesLE(toMontgomery(G1zero[2]), f1size)
    ]
  );
  const G2gen = [
    [
      352701069587466618187139116011060144890029952792775240219908644239793785735715026873347600343865175952761926303160n,
      3059144344244213709971259814753781636986470325476647558659373206291635324768958432433509563104347017837885763365758n
    ],
    [
      1985150602287291935568054521177171638300868978215655730859378665066344726373823718423869104263333984641494340347905n,
      927553665492332455747201965776037880757740193453592970025027978793976877002675564980949289727957565575433344219582n
    ],
    [
      1n,
      0n
    ]
  ];
  const pG2gen = module.alloc(
    [
      ...utils$1.bigInt2BytesLE(toMontgomery(G2gen[0][0]), f1size),
      ...utils$1.bigInt2BytesLE(toMontgomery(G2gen[0][1]), f1size),
      ...utils$1.bigInt2BytesLE(toMontgomery(G2gen[1][0]), f1size),
      ...utils$1.bigInt2BytesLE(toMontgomery(G2gen[1][1]), f1size),
      ...utils$1.bigInt2BytesLE(toMontgomery(G2gen[2][0]), f1size),
      ...utils$1.bigInt2BytesLE(toMontgomery(G2gen[2][1]), f1size)
    ]
  );
  const G2zero = [
    [
      0n,
      0n
    ],
    [
      1n,
      0n
    ],
    [
      0n,
      0n
    ]
  ];
  const pG2zero = module.alloc(
    [
      ...utils$1.bigInt2BytesLE(toMontgomery(G2zero[0][0]), f1size),
      ...utils$1.bigInt2BytesLE(toMontgomery(G2zero[0][1]), f1size),
      ...utils$1.bigInt2BytesLE(toMontgomery(G2zero[1][0]), f1size),
      ...utils$1.bigInt2BytesLE(toMontgomery(G2zero[1][1]), f1size),
      ...utils$1.bigInt2BytesLE(toMontgomery(G2zero[2][0]), f1size),
      ...utils$1.bigInt2BytesLE(toMontgomery(G2zero[2][1]), f1size)
    ]
  );
  const pOneT = module.alloc([
    ...utils$1.bigInt2BytesLE(toMontgomery(1n), f1size),
    ...utils$1.bigInt2BytesLE(toMontgomery(0n), f1size),
    ...utils$1.bigInt2BytesLE(toMontgomery(0n), f1size),
    ...utils$1.bigInt2BytesLE(toMontgomery(0n), f1size),
    ...utils$1.bigInt2BytesLE(toMontgomery(0n), f1size),
    ...utils$1.bigInt2BytesLE(toMontgomery(0n), f1size),
    ...utils$1.bigInt2BytesLE(toMontgomery(0n), f1size),
    ...utils$1.bigInt2BytesLE(toMontgomery(0n), f1size),
    ...utils$1.bigInt2BytesLE(toMontgomery(0n), f1size),
    ...utils$1.bigInt2BytesLE(toMontgomery(0n), f1size),
    ...utils$1.bigInt2BytesLE(toMontgomery(0n), f1size),
    ...utils$1.bigInt2BytesLE(toMontgomery(0n), f1size)
  ]);
  const pBls12381Twist = module.alloc([
    ...utils$1.bigInt2BytesLE(toMontgomery(1n), f1size),
    ...utils$1.bigInt2BytesLE(toMontgomery(1n), f1size)
  ]);
  function build_mulNR2() {
    const f = module.addFunction(f2mPrefix + "_mulNR");
    f.addParam("x", "i32");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    const x0c = c.i32_const(module.alloc(f1size));
    const x0 = c.getLocal("x");
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(f1size));
    const r0 = c.getLocal("pr");
    const r1 = c.i32_add(c.getLocal("pr"), c.i32_const(f1size));
    f.addCode(
      c.call(f1mPrefix + "_copy", x0, x0c),
      c.call(f1mPrefix + "_sub", x0, x1, r0),
      c.call(f1mPrefix + "_add", x0c, x1, r1)
    );
  }
  build_mulNR2();
  const f6mPrefix = buildF3m2(module, f2mPrefix + "_mulNR", "f6m", "f2m");
  function build_mulNR6() {
    const f = module.addFunction(f6mPrefix + "_mulNR");
    f.addParam("x", "i32");
    f.addParam("pr", "i32");
    const c = f.getCodeBuilder();
    const c0copy = c.i32_const(module.alloc(f1size * 2));
    f.addCode(
      c.call(
        f2mPrefix + "_copy",
        c.getLocal("x"),
        c0copy
      ),
      c.call(
        f2mPrefix + "_mulNR",
        c.i32_add(c.getLocal("x"), c.i32_const(n8q * 4)),
        c.getLocal("pr")
      ),
      c.call(
        f2mPrefix + "_copy",
        c.i32_add(c.getLocal("x"), c.i32_const(n8q * 2)),
        c.i32_add(c.getLocal("pr"), c.i32_const(n8q * 4))
      ),
      c.call(
        f2mPrefix + "_copy",
        c0copy,
        c.i32_add(c.getLocal("pr"), c.i32_const(n8q * 2))
      )
    );
  }
  build_mulNR6();
  const ftmPrefix = buildF2m2(module, f6mPrefix + "_mulNR", "ftm", f6mPrefix);
  const ateLoopCount = 0xd201000000010000n;
  const ateLoopBitBytes = bits2(ateLoopCount);
  const pAteLoopBitBytes = module.alloc(ateLoopBitBytes);
  const ateCoefSize = 3 * f2size;
  const ateNDblCoefs = ateLoopBitBytes.length - 1;
  const ateNAddCoefs = ateLoopBitBytes.reduce((acc, b) => acc + (b != 0 ? 1 : 0), 0);
  const ateNCoefs = ateNAddCoefs + ateNDblCoefs + 1;
  const prePSize = 3 * 2 * n8q;
  const preQSize = 3 * n8q * 2 + ateNCoefs * ateCoefSize;
  const finalExpIsNegative = true;
  const finalExpZ = 15132376222941642752n;
  module.modules[prefix] = {
    n64q,
    n64r,
    n8q,
    n8r,
    pG1gen,
    pG1zero,
    pG1b,
    pG2gen,
    pG2zero,
    pG2b,
    pq: module.modules["f1m"].pq,
    pr,
    pOneT,
    r,
    q,
    prePSize,
    preQSize
  };
  function naf2(n) {
    let E = n;
    const res = [];
    while (E > 0n) {
      if (isOdd(E)) {
        const z = 2 - Number(E % 4n);
        res.push(z);
        E = E - BigInt(z);
      } else {
        res.push(0);
      }
      E = E >> 1n;
    }
    return res;
  }
  function bits2(n) {
    let E = n;
    const res = [];
    while (E > 0n) {
      if (isOdd(E)) {
        res.push(1);
      } else {
        res.push(0);
      }
      E = E >> 1n;
    }
    return res;
  }
  function buildPrepareG1() {
    const f = module.addFunction(prefix + "_prepareG1");
    f.addParam("pP", "i32");
    f.addParam("ppreP", "i32");
    const c = f.getCodeBuilder();
    f.addCode(
      c.call(g1mPrefix + "_normalize", c.getLocal("pP"), c.getLocal("ppreP"))
      // TODO Remove if already in affine
    );
  }
  function buildPrepDoubleStep() {
    const f = module.addFunction(prefix + "_prepDblStep");
    f.addParam("R", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const Rx = c.getLocal("R");
    const Ry = c.i32_add(c.getLocal("R"), c.i32_const(2 * n8q));
    const Rz = c.i32_add(c.getLocal("R"), c.i32_const(4 * n8q));
    const t0 = c.getLocal("r");
    const t3 = c.i32_add(c.getLocal("r"), c.i32_const(2 * n8q));
    const t6 = c.i32_add(c.getLocal("r"), c.i32_const(4 * n8q));
    const zsquared = c.i32_const(module.alloc(f2size));
    const t1 = c.i32_const(module.alloc(f2size));
    const t2 = c.i32_const(module.alloc(f2size));
    const t4 = c.i32_const(module.alloc(f2size));
    const t5 = c.i32_const(module.alloc(f2size));
    f.addCode(
      // tmp0 = r.x.square();
      c.call(f2mPrefix + "_square", Rx, t0),
      // tmp1 = r.y.square();
      c.call(f2mPrefix + "_square", Ry, t1),
      // tmp2 = tmp1.square();
      c.call(f2mPrefix + "_square", t1, t2),
      // tmp3 = (tmp1 + r.x).square() - tmp0 - tmp2;
      c.call(f2mPrefix + "_add", t1, Rx, t3),
      c.call(f2mPrefix + "_square", t3, t3),
      c.call(f2mPrefix + "_sub", t3, t0, t3),
      c.call(f2mPrefix + "_sub", t3, t2, t3),
      // tmp3 = tmp3 + tmp3;
      c.call(f2mPrefix + "_add", t3, t3, t3),
      // tmp4 = tmp0 + tmp0 + tmp0;
      c.call(f2mPrefix + "_add", t0, t0, t4),
      c.call(f2mPrefix + "_add", t4, t0, t4),
      // tmp6 = r.x + tmp4;
      c.call(f2mPrefix + "_add", Rx, t4, t6),
      // tmp5 = tmp4.square();
      c.call(f2mPrefix + "_square", t4, t5),
      // zsquared = r.z.square();
      c.call(f2mPrefix + "_square", Rz, zsquared),
      // r.x = tmp5 - tmp3 - tmp3;
      c.call(f2mPrefix + "_sub", t5, t3, Rx),
      c.call(f2mPrefix + "_sub", Rx, t3, Rx),
      // r.z = (r.z + r.y).square() - tmp1 - zsquared;
      c.call(f2mPrefix + "_add", Rz, Ry, Rz),
      c.call(f2mPrefix + "_square", Rz, Rz),
      c.call(f2mPrefix + "_sub", Rz, t1, Rz),
      c.call(f2mPrefix + "_sub", Rz, zsquared, Rz),
      // r.y = (tmp3 - r.x) * tmp4;
      c.call(f2mPrefix + "_sub", t3, Rx, Ry),
      c.call(f2mPrefix + "_mul", Ry, t4, Ry),
      // tmp2 = tmp2 + tmp2;
      c.call(f2mPrefix + "_add", t2, t2, t2),
      // tmp2 = tmp2 + tmp2;
      c.call(f2mPrefix + "_add", t2, t2, t2),
      // tmp2 = tmp2 + tmp2;
      c.call(f2mPrefix + "_add", t2, t2, t2),
      // r.y -= tmp2;
      c.call(f2mPrefix + "_sub", Ry, t2, Ry),
      // tmp3 = tmp4 * zsquared;
      c.call(f2mPrefix + "_mul", t4, zsquared, t3),
      // tmp3 = tmp3 + tmp3;
      c.call(f2mPrefix + "_add", t3, t3, t3),
      // tmp3 = -tmp3;
      c.call(f2mPrefix + "_neg", t3, t3),
      // tmp6 = tmp6.square() - tmp0 - tmp5;
      c.call(f2mPrefix + "_square", t6, t6),
      c.call(f2mPrefix + "_sub", t6, t0, t6),
      c.call(f2mPrefix + "_sub", t6, t5, t6),
      // tmp1 = tmp1 + tmp1;
      c.call(f2mPrefix + "_add", t1, t1, t1),
      // tmp1 = tmp1 + tmp1;
      c.call(f2mPrefix + "_add", t1, t1, t1),
      // tmp6 = tmp6 - tmp1;
      c.call(f2mPrefix + "_sub", t6, t1, t6),
      // tmp0 = r.z * zsquared;
      c.call(f2mPrefix + "_mul", Rz, zsquared, t0),
      // tmp0 = tmp0 + tmp0;
      c.call(f2mPrefix + "_add", t0, t0, t0)
    );
  }
  function buildPrepAddStep() {
    const f = module.addFunction(prefix + "_prepAddStep");
    f.addParam("R", "i32");
    f.addParam("Q", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const Rx = c.getLocal("R");
    const Ry = c.i32_add(c.getLocal("R"), c.i32_const(2 * n8q));
    const Rz = c.i32_add(c.getLocal("R"), c.i32_const(4 * n8q));
    const Qx = c.getLocal("Q");
    const Qy = c.i32_add(c.getLocal("Q"), c.i32_const(2 * n8q));
    const t10 = c.getLocal("r");
    const t1 = c.i32_add(c.getLocal("r"), c.i32_const(2 * n8q));
    const t9 = c.i32_add(c.getLocal("r"), c.i32_const(4 * n8q));
    const zsquared = c.i32_const(module.alloc(f2size));
    const ysquared = c.i32_const(module.alloc(f2size));
    const ztsquared = c.i32_const(module.alloc(f2size));
    const t0 = c.i32_const(module.alloc(f2size));
    const t2 = c.i32_const(module.alloc(f2size));
    const t3 = c.i32_const(module.alloc(f2size));
    const t4 = c.i32_const(module.alloc(f2size));
    const t5 = c.i32_const(module.alloc(f2size));
    const t6 = c.i32_const(module.alloc(f2size));
    const t7 = c.i32_const(module.alloc(f2size));
    const t8 = c.i32_const(module.alloc(f2size));
    f.addCode(
      // zsquared = r.z.square();
      c.call(f2mPrefix + "_square", Rz, zsquared),
      // ysquared = q.y.square();
      c.call(f2mPrefix + "_square", Qy, ysquared),
      // t0 = zsquared * q.x;
      c.call(f2mPrefix + "_mul", zsquared, Qx, t0),
      // t1 = ((q.y + r.z).square() - ysquared - zsquared) * zsquared;
      c.call(f2mPrefix + "_add", Qy, Rz, t1),
      c.call(f2mPrefix + "_square", t1, t1),
      c.call(f2mPrefix + "_sub", t1, ysquared, t1),
      c.call(f2mPrefix + "_sub", t1, zsquared, t1),
      c.call(f2mPrefix + "_mul", t1, zsquared, t1),
      // t2 = t0 - r.x;
      c.call(f2mPrefix + "_sub", t0, Rx, t2),
      // t3 = t2.square();
      c.call(f2mPrefix + "_square", t2, t3),
      // t4 = t3 + t3;
      c.call(f2mPrefix + "_add", t3, t3, t4),
      // t4 = t4 + t4;
      c.call(f2mPrefix + "_add", t4, t4, t4),
      // t5 = t4 * t2;
      c.call(f2mPrefix + "_mul", t4, t2, t5),
      // t6 = t1 - r.y - r.y;
      c.call(f2mPrefix + "_sub", t1, Ry, t6),
      c.call(f2mPrefix + "_sub", t6, Ry, t6),
      // t9 = t6 * q.x;
      c.call(f2mPrefix + "_mul", t6, Qx, t9),
      // t7 = t4 * r.x;
      c.call(f2mPrefix + "_mul", t4, Rx, t7),
      // r.x = t6.square() - t5 - t7 - t7;
      c.call(f2mPrefix + "_square", t6, Rx),
      c.call(f2mPrefix + "_sub", Rx, t5, Rx),
      c.call(f2mPrefix + "_sub", Rx, t7, Rx),
      c.call(f2mPrefix + "_sub", Rx, t7, Rx),
      // r.z = (r.z + t2).square() - zsquared - t3;
      c.call(f2mPrefix + "_add", Rz, t2, Rz),
      c.call(f2mPrefix + "_square", Rz, Rz),
      c.call(f2mPrefix + "_sub", Rz, zsquared, Rz),
      c.call(f2mPrefix + "_sub", Rz, t3, Rz),
      // t10 = q.y + r.z;
      c.call(f2mPrefix + "_add", Qy, Rz, t10),
      // t8 = (t7 - r.x) * t6;
      c.call(f2mPrefix + "_sub", t7, Rx, t8),
      c.call(f2mPrefix + "_mul", t8, t6, t8),
      // t0 = r.y * t5;
      c.call(f2mPrefix + "_mul", Ry, t5, t0),
      // t0 = t0 + t0;
      c.call(f2mPrefix + "_add", t0, t0, t0),
      // r.y = t8 - t0;
      c.call(f2mPrefix + "_sub", t8, t0, Ry),
      // t10 = t10.square() - ysquared;
      c.call(f2mPrefix + "_square", t10, t10),
      c.call(f2mPrefix + "_sub", t10, ysquared, t10),
      // ztsquared = r.z.square();
      c.call(f2mPrefix + "_square", Rz, ztsquared),
      // t10 = t10 - ztsquared;
      c.call(f2mPrefix + "_sub", t10, ztsquared, t10),
      // t9 = t9 + t9 - t10;
      c.call(f2mPrefix + "_add", t9, t9, t9),
      c.call(f2mPrefix + "_sub", t9, t10, t9),
      // t10 = r.z + r.z;
      c.call(f2mPrefix + "_add", Rz, Rz, t10),
      // t6 = -t6;
      c.call(f2mPrefix + "_neg", t6, t6),
      // t1 = t6 + t6;
      c.call(f2mPrefix + "_add", t6, t6, t1)
    );
  }
  function buildPrepareG2() {
    const f = module.addFunction(prefix + "_prepareG2");
    f.addParam("pQ", "i32");
    f.addParam("ppreQ", "i32");
    f.addLocal("pCoef", "i32");
    f.addLocal("i", "i32");
    const c = f.getCodeBuilder();
    const Q = c.getLocal("pQ");
    const pR = module.alloc(f2size * 3);
    const R = c.i32_const(pR);
    const base = c.getLocal("ppreQ");
    f.addCode(
      c.call(g2mPrefix + "_normalize", Q, base),
      c.if(
        c.call(g2mPrefix + "_isZero", base),
        c.ret([])
      ),
      c.call(g2mPrefix + "_copy", base, R),
      c.setLocal("pCoef", c.i32_add(c.getLocal("ppreQ"), c.i32_const(f2size * 3)))
    );
    f.addCode(
      c.setLocal("i", c.i32_const(ateLoopBitBytes.length - 2)),
      c.block(c.loop(
        c.call(prefix + "_prepDblStep", R, c.getLocal("pCoef")),
        c.setLocal("pCoef", c.i32_add(c.getLocal("pCoef"), c.i32_const(ateCoefSize))),
        c.if(
          c.i32_load8_s(c.getLocal("i"), pAteLoopBitBytes),
          [
            ...c.call(prefix + "_prepAddStep", R, base, c.getLocal("pCoef")),
            ...c.setLocal("pCoef", c.i32_add(c.getLocal("pCoef"), c.i32_const(ateCoefSize)))
          ]
        ),
        c.br_if(1, c.i32_eqz(c.getLocal("i"))),
        c.setLocal("i", c.i32_sub(c.getLocal("i"), c.i32_const(1))),
        c.br(0)
      ))
    );
  }
  function buildF6Mul1() {
    const f = module.addFunction(f6mPrefix + "_mul1");
    f.addParam("pA", "i32");
    f.addParam("pC1", "i32");
    f.addParam("pR", "i32");
    const c = f.getCodeBuilder();
    const A_c0 = c.getLocal("pA");
    const A_c1 = c.i32_add(c.getLocal("pA"), c.i32_const(f1size * 2));
    const A_c2 = c.i32_add(c.getLocal("pA"), c.i32_const(f1size * 4));
    const c1 = c.getLocal("pC1");
    const t1 = c.getLocal("pR");
    const t2 = c.i32_add(c.getLocal("pR"), c.i32_const(f1size * 2));
    const b_b = c.i32_add(c.getLocal("pR"), c.i32_const(f1size * 4));
    const Ac0_Ac1 = c.i32_const(module.alloc(f1size * 2));
    const Ac1_Ac2 = c.i32_const(module.alloc(f1size * 2));
    f.addCode(
      c.call(f2mPrefix + "_add", A_c0, A_c1, Ac0_Ac1),
      c.call(f2mPrefix + "_add", A_c1, A_c2, Ac1_Ac2),
      // let b_b = self.c1 * c1;
      c.call(f2mPrefix + "_mul", A_c1, c1, b_b),
      // let t1 = (self.c1 + self.c2) * c1 - b_b;
      c.call(f2mPrefix + "_mul", Ac1_Ac2, c1, t1),
      c.call(f2mPrefix + "_sub", t1, b_b, t1),
      // let t1 = t1.mul_by_nonresidue();
      c.call(f2mPrefix + "_mulNR", t1, t1),
      // let t2 = (self.c0 + self.c1) * c1 - b_b;
      c.call(f2mPrefix + "_mul", Ac0_Ac1, c1, t2),
      c.call(f2mPrefix + "_sub", t2, b_b, t2)
    );
  }
  buildF6Mul1();
  function buildF6Mul01() {
    const f = module.addFunction(f6mPrefix + "_mul01");
    f.addParam("pA", "i32");
    f.addParam("pC0", "i32");
    f.addParam("pC1", "i32");
    f.addParam("pR", "i32");
    const c = f.getCodeBuilder();
    const A_c0 = c.getLocal("pA");
    const A_c1 = c.i32_add(c.getLocal("pA"), c.i32_const(f1size * 2));
    const A_c2 = c.i32_add(c.getLocal("pA"), c.i32_const(f1size * 4));
    const c0 = c.getLocal("pC0");
    const c1 = c.getLocal("pC1");
    const t1 = c.getLocal("pR");
    const t2 = c.i32_add(c.getLocal("pR"), c.i32_const(f1size * 2));
    const t3 = c.i32_add(c.getLocal("pR"), c.i32_const(f1size * 4));
    const a_a = c.i32_const(module.alloc(f1size * 2));
    const b_b = c.i32_const(module.alloc(f1size * 2));
    const Ac0_Ac1 = c.i32_const(module.alloc(f1size * 2));
    const Ac0_Ac2 = c.i32_const(module.alloc(f1size * 2));
    f.addCode(
      // let a_a = self.c0 * c0;
      c.call(f2mPrefix + "_mul", A_c0, c0, a_a),
      // let b_b = self.c1 * c1;
      c.call(f2mPrefix + "_mul", A_c1, c1, b_b),
      c.call(f2mPrefix + "_add", A_c0, A_c1, Ac0_Ac1),
      c.call(f2mPrefix + "_add", A_c0, A_c2, Ac0_Ac2),
      // let t1 = (self.c1 + self.c2) * c1 - b_b;
      c.call(f2mPrefix + "_add", A_c1, A_c2, t1),
      c.call(f2mPrefix + "_mul", t1, c1, t1),
      c.call(f2mPrefix + "_sub", t1, b_b, t1),
      // let t1 = t1.mul_by_nonresidue() + a_a;
      c.call(f2mPrefix + "_mulNR", t1, t1),
      c.call(f2mPrefix + "_add", t1, a_a, t1),
      // let t2 = (c0 + c1) * (self.c0 + self.c1) - a_a - b_b;
      c.call(f2mPrefix + "_add", c0, c1, t2),
      c.call(f2mPrefix + "_mul", t2, Ac0_Ac1, t2),
      c.call(f2mPrefix + "_sub", t2, a_a, t2),
      c.call(f2mPrefix + "_sub", t2, b_b, t2),
      // let t3 = (self.c0 + self.c2) * c0 - a_a + b_b;
      c.call(f2mPrefix + "_mul", Ac0_Ac2, c0, t3),
      c.call(f2mPrefix + "_sub", t3, a_a, t3),
      c.call(f2mPrefix + "_add", t3, b_b, t3)
    );
  }
  buildF6Mul01();
  function buildF12Mul014() {
    const f = module.addFunction(ftmPrefix + "_mul014");
    f.addParam("pA", "i32");
    f.addParam("pC0", "i32");
    f.addParam("pC1", "i32");
    f.addParam("pC4", "i32");
    f.addParam("pR", "i32");
    const c = f.getCodeBuilder();
    const A_c0 = c.getLocal("pA");
    const A_c1 = c.i32_add(c.getLocal("pA"), c.i32_const(f1size * 6));
    const c0 = c.getLocal("pC0");
    const c1 = c.getLocal("pC1");
    const c4 = c.getLocal("pC4");
    const aa = c.i32_const(module.alloc(f1size * 6));
    const bb = c.i32_const(module.alloc(f1size * 6));
    const o = c.i32_const(module.alloc(f1size * 2));
    const R_c0 = c.getLocal("pR");
    const R_c1 = c.i32_add(c.getLocal("pR"), c.i32_const(f1size * 6));
    f.addCode(
      // let aa = self.c0.mul_by_01(c0, c1);
      c.call(f6mPrefix + "_mul01", A_c0, c0, c1, aa),
      // let bb = self.c1.mul_by_1(c4);
      c.call(f6mPrefix + "_mul1", A_c1, c4, bb),
      // let o = c1 + c4;
      c.call(f2mPrefix + "_add", c1, c4, o),
      // let c1 = self.c1 + self.c0;
      c.call(f6mPrefix + "_add", A_c1, A_c0, R_c1),
      // let c1 = c1.mul_by_01(c0, &o);
      c.call(f6mPrefix + "_mul01", R_c1, c0, o, R_c1),
      // let c1 = c1 - aa - bb;
      c.call(f6mPrefix + "_sub", R_c1, aa, R_c1),
      c.call(f6mPrefix + "_sub", R_c1, bb, R_c1),
      // let c0 = bb;
      c.call(f6mPrefix + "_copy", bb, R_c0),
      // let c0 = c0.mul_by_nonresidue();
      c.call(f6mPrefix + "_mulNR", R_c0, R_c0),
      // let c0 = c0 + aa;
      c.call(f6mPrefix + "_add", R_c0, aa, R_c0)
    );
  }
  buildF12Mul014();
  function buildELL() {
    const f = module.addFunction(prefix + "_ell");
    f.addParam("pP", "i32");
    f.addParam("pCoefs", "i32");
    f.addParam("pF", "i32");
    const c = f.getCodeBuilder();
    const Px = c.getLocal("pP");
    const Py = c.i32_add(c.getLocal("pP"), c.i32_const(n8q));
    const F = c.getLocal("pF");
    const coef0_0 = c.getLocal("pCoefs");
    const coef0_1 = c.i32_add(c.getLocal("pCoefs"), c.i32_const(f1size));
    const coef1_0 = c.i32_add(c.getLocal("pCoefs"), c.i32_const(f1size * 2));
    const coef1_1 = c.i32_add(c.getLocal("pCoefs"), c.i32_const(f1size * 3));
    const coef2 = c.i32_add(c.getLocal("pCoefs"), c.i32_const(f1size * 4));
    const pc0 = module.alloc(f1size * 2);
    const c0 = c.i32_const(pc0);
    const c0_c0 = c.i32_const(pc0);
    const c0_c1 = c.i32_const(pc0 + f1size);
    const pc1 = module.alloc(f1size * 2);
    const c1 = c.i32_const(pc1);
    const c1_c0 = c.i32_const(pc1);
    const c1_c1 = c.i32_const(pc1 + f1size);
    f.addCode(
      //     let mut c0 = coeffs.0;
      //     let mut c1 = coeffs.1;
      //
      //    c0.c0 *= p.y;
      //    c0.c1 *= p.y;
      //
      //    c1.c0 *= p.x;
      //    c1.c1 *= p.x;
      //
      //     f.mul_by_014(&coeffs.2, &c1, &c0)
      c.call(f1mPrefix + "_mul", coef0_0, Py, c0_c0),
      c.call(f1mPrefix + "_mul", coef0_1, Py, c0_c1),
      c.call(f1mPrefix + "_mul", coef1_0, Px, c1_c0),
      c.call(f1mPrefix + "_mul", coef1_1, Px, c1_c1),
      c.call(ftmPrefix + "_mul014", F, coef2, c1, c0, F)
    );
  }
  buildELL();
  function buildMillerLoop() {
    const f = module.addFunction(prefix + "_millerLoop");
    f.addParam("ppreP", "i32");
    f.addParam("ppreQ", "i32");
    f.addParam("r", "i32");
    f.addLocal("pCoef", "i32");
    f.addLocal("i", "i32");
    const c = f.getCodeBuilder();
    const preP = c.getLocal("ppreP");
    const coefs = c.getLocal("pCoef");
    const F = c.getLocal("r");
    f.addCode(
      c.call(ftmPrefix + "_one", F),
      c.if(
        c.call(g1mPrefix + "_isZero", preP),
        c.ret([])
      ),
      c.if(
        c.call(g1mPrefix + "_isZero", c.getLocal("ppreQ")),
        c.ret([])
      ),
      c.setLocal("pCoef", c.i32_add(c.getLocal("ppreQ"), c.i32_const(f2size * 3))),
      c.setLocal("i", c.i32_const(ateLoopBitBytes.length - 2)),
      c.block(c.loop(
        c.call(prefix + "_ell", preP, coefs, F),
        c.setLocal("pCoef", c.i32_add(c.getLocal("pCoef"), c.i32_const(ateCoefSize))),
        c.if(
          c.i32_load8_s(c.getLocal("i"), pAteLoopBitBytes),
          [
            ...c.call(prefix + "_ell", preP, coefs, F),
            ...c.setLocal("pCoef", c.i32_add(c.getLocal("pCoef"), c.i32_const(ateCoefSize)))
          ]
        ),
        c.call(ftmPrefix + "_square", F, F),
        c.br_if(1, c.i32_eq(c.getLocal("i"), c.i32_const(1))),
        c.setLocal("i", c.i32_sub(c.getLocal("i"), c.i32_const(1))),
        c.br(0)
      )),
      c.call(prefix + "_ell", preP, coefs, F)
    );
    {
      f.addCode(
        c.call(ftmPrefix + "_conjugate", F, F)
      );
    }
  }
  function buildFrobeniusMap(n) {
    const F12 = [
      [
        [1n, 0n],
        [1n, 0n],
        [1n, 0n],
        [1n, 0n],
        [1n, 0n],
        [1n, 0n],
        [1n, 0n],
        [1n, 0n],
        [1n, 0n],
        [1n, 0n],
        [1n, 0n],
        [1n, 0n]
      ],
      [
        [1n, 0n],
        [3850754370037169011952147076051364057158807420970682438676050522613628423219637725072182697113062777891589506424760n, 151655185184498381465642749684540099398075398968325446656007613510403227271200139370504932015952886146304766135027n],
        [793479390729215512621379701633421447060886740281060493010456487427281649075476305620758731620351n, 0n],
        [2973677408986561043442465346520108879172042883009249989176415018091420807192182638567116318576472649347015917690530n, 1028732146235106349975324479215795277384839936929757896155643118032610843298655225875571310552543014690878354869257n],
        [793479390729215512621379701633421447060886740281060493010456487427281649075476305620758731620350n, 0n],
        [3125332594171059424908108096204648978570118281977575435832422631601824034463382777937621250592425535493320683825557n, 877076961050607968509681729531255177986764537961432449499635504522207616027455086505066378536590128544573588734230n],
        [4002409555221667393417789825735904156556882819939007885332058136124031650490837864442687629129015664037894272559786n, 0n],
        [151655185184498381465642749684540099398075398968325446656007613510403227271200139370504932015952886146304766135027n, 3850754370037169011952147076051364057158807420970682438676050522613628423219637725072182697113062777891589506424760n],
        [4002409555221667392624310435006688643935503118305586438271171395842971157480381377015405980053539358417135540939436n, 0n],
        [1028732146235106349975324479215795277384839936929757896155643118032610843298655225875571310552543014690878354869257n, 2973677408986561043442465346520108879172042883009249989176415018091420807192182638567116318576472649347015917690530n],
        [4002409555221667392624310435006688643935503118305586438271171395842971157480381377015405980053539358417135540939437n, 0n],
        [877076961050607968509681729531255177986764537961432449499635504522207616027455086505066378536590128544573588734230n, 3125332594171059424908108096204648978570118281977575435832422631601824034463382777937621250592425535493320683825557n]
      ]
    ];
    const F6 = [
      [
        [1n, 0n],
        [1n, 0n],
        [1n, 0n],
        [1n, 0n],
        [1n, 0n],
        [1n, 0n]
      ],
      [
        [1n, 0n],
        [0n, 4002409555221667392624310435006688643935503118305586438271171395842971157480381377015405980053539358417135540939436n],
        [793479390729215512621379701633421447060886740281060493010456487427281649075476305620758731620350n, 0n],
        [0n, 1n],
        [4002409555221667392624310435006688643935503118305586438271171395842971157480381377015405980053539358417135540939436n, 0n],
        [0n, 793479390729215512621379701633421447060886740281060493010456487427281649075476305620758731620350n]
      ],
      [
        [1n, 0n],
        [4002409555221667392624310435006688643935503118305586438271171395842971157480381377015405980053539358417135540939437n, 0n],
        [4002409555221667392624310435006688643935503118305586438271171395842971157480381377015405980053539358417135540939436n, 0n],
        [4002409555221667393417789825735904156556882819939007885332058136124031650490837864442687629129015664037894272559786n, 0n],
        [793479390729215512621379701633421447060886740281060493010456487427281649075476305620758731620350n, 0n],
        [793479390729215512621379701633421447060886740281060493010456487427281649075476305620758731620351n, 0n]
      ]
    ];
    const f = module.addFunction(ftmPrefix + "_frobeniusMap" + n);
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    for (let i = 0; i < 6; i++) {
      const X = i == 0 ? c.getLocal("x") : c.i32_add(c.getLocal("x"), c.i32_const(i * f2size));
      const Xc0 = X;
      const Xc1 = c.i32_add(c.getLocal("x"), c.i32_const(i * f2size + f1size));
      const R = i == 0 ? c.getLocal("r") : c.i32_add(c.getLocal("r"), c.i32_const(i * f2size));
      const Rc0 = R;
      const Rc1 = c.i32_add(c.getLocal("r"), c.i32_const(i * f2size + f1size));
      const coef = mul2(F12[Math.floor(i / 3)][n % 12], F6[i % 3][n % 6]);
      const pCoef = module.alloc([
        ...utils$1.bigInt2BytesLE(toMontgomery(coef[0]), n8q),
        ...utils$1.bigInt2BytesLE(toMontgomery(coef[1]), n8q)
      ]);
      if (n % 2 == 1) {
        f.addCode(
          c.call(f1mPrefix + "_copy", Xc0, Rc0),
          c.call(f1mPrefix + "_neg", Xc1, Rc1),
          c.call(f2mPrefix + "_mul", R, c.i32_const(pCoef), R)
        );
      } else {
        f.addCode(c.call(f2mPrefix + "_mul", X, c.i32_const(pCoef), R));
      }
    }
    function mul2(a, b) {
      const ac0 = a[0];
      const ac1 = a[1];
      const bc0 = b[0];
      const bc1 = b[1];
      const res = [
        (ac0 * bc0 - ac1 * bc1) % q,
        (ac0 * bc1 + ac1 * bc0) % q
      ];
      if (isNegative$1(res[0])) res[0] = res[0] + q;
      return res;
    }
  }
  function buildCyclotomicSquare() {
    const f = module.addFunction(prefix + "__cyclotomicSquare");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const x0 = c.getLocal("x");
    const x4 = c.i32_add(c.getLocal("x"), c.i32_const(f2size));
    const x3 = c.i32_add(c.getLocal("x"), c.i32_const(2 * f2size));
    const x2 = c.i32_add(c.getLocal("x"), c.i32_const(3 * f2size));
    const x1 = c.i32_add(c.getLocal("x"), c.i32_const(4 * f2size));
    const x5 = c.i32_add(c.getLocal("x"), c.i32_const(5 * f2size));
    const r0 = c.getLocal("r");
    const r4 = c.i32_add(c.getLocal("r"), c.i32_const(f2size));
    const r3 = c.i32_add(c.getLocal("r"), c.i32_const(2 * f2size));
    const r2 = c.i32_add(c.getLocal("r"), c.i32_const(3 * f2size));
    const r1 = c.i32_add(c.getLocal("r"), c.i32_const(4 * f2size));
    const r5 = c.i32_add(c.getLocal("r"), c.i32_const(5 * f2size));
    const t0 = c.i32_const(module.alloc(f2size));
    const t1 = c.i32_const(module.alloc(f2size));
    const t2 = c.i32_const(module.alloc(f2size));
    const t3 = c.i32_const(module.alloc(f2size));
    const t4 = c.i32_const(module.alloc(f2size));
    const t5 = c.i32_const(module.alloc(f2size));
    const tmp = c.i32_const(module.alloc(f2size));
    const AUX = c.i32_const(module.alloc(f2size));
    f.addCode(
      //    // t0 + t1*y = (z0 + z1*y)^2 = a^2
      //    tmp = z0 * z1;
      //    t0 = (z0 + z1) * (z0 + my_Fp6::non_residue * z1) - tmp - my_Fp6::non_residue * tmp;
      //    t1 = tmp + tmp;
      c.call(f2mPrefix + "_mul", x0, x1, tmp),
      c.call(f2mPrefix + "_mulNR", x1, t0),
      c.call(f2mPrefix + "_add", x0, t0, t0),
      c.call(f2mPrefix + "_add", x0, x1, AUX),
      c.call(f2mPrefix + "_mul", AUX, t0, t0),
      c.call(f2mPrefix + "_mulNR", tmp, AUX),
      c.call(f2mPrefix + "_add", tmp, AUX, AUX),
      c.call(f2mPrefix + "_sub", t0, AUX, t0),
      c.call(f2mPrefix + "_add", tmp, tmp, t1),
      //  // t2 + t3*y = (z2 + z3*y)^2 = b^2
      //  tmp = z2 * z3;
      //  t2 = (z2 + z3) * (z2 + my_Fp6::non_residue * z3) - tmp - my_Fp6::non_residue * tmp;
      //  t3 = tmp + tmp;
      c.call(f2mPrefix + "_mul", x2, x3, tmp),
      c.call(f2mPrefix + "_mulNR", x3, t2),
      c.call(f2mPrefix + "_add", x2, t2, t2),
      c.call(f2mPrefix + "_add", x2, x3, AUX),
      c.call(f2mPrefix + "_mul", AUX, t2, t2),
      c.call(f2mPrefix + "_mulNR", tmp, AUX),
      c.call(f2mPrefix + "_add", tmp, AUX, AUX),
      c.call(f2mPrefix + "_sub", t2, AUX, t2),
      c.call(f2mPrefix + "_add", tmp, tmp, t3),
      //  // t4 + t5*y = (z4 + z5*y)^2 = c^2
      //  tmp = z4 * z5;
      //  t4 = (z4 + z5) * (z4 + my_Fp6::non_residue * z5) - tmp - my_Fp6::non_residue * tmp;
      //  t5 = tmp + tmp;
      c.call(f2mPrefix + "_mul", x4, x5, tmp),
      c.call(f2mPrefix + "_mulNR", x5, t4),
      c.call(f2mPrefix + "_add", x4, t4, t4),
      c.call(f2mPrefix + "_add", x4, x5, AUX),
      c.call(f2mPrefix + "_mul", AUX, t4, t4),
      c.call(f2mPrefix + "_mulNR", tmp, AUX),
      c.call(f2mPrefix + "_add", tmp, AUX, AUX),
      c.call(f2mPrefix + "_sub", t4, AUX, t4),
      c.call(f2mPrefix + "_add", tmp, tmp, t5),
      // For A
      // z0 = 3 * t0 - 2 * z0
      c.call(f2mPrefix + "_sub", t0, x0, r0),
      c.call(f2mPrefix + "_add", r0, r0, r0),
      c.call(f2mPrefix + "_add", t0, r0, r0),
      // z1 = 3 * t1 + 2 * z1
      c.call(f2mPrefix + "_add", t1, x1, r1),
      c.call(f2mPrefix + "_add", r1, r1, r1),
      c.call(f2mPrefix + "_add", t1, r1, r1),
      // For B
      // z2 = 3 * (xi * t5) + 2 * z2
      c.call(f2mPrefix + "_mul", t5, c.i32_const(pBls12381Twist), AUX),
      c.call(f2mPrefix + "_add", AUX, x2, r2),
      c.call(f2mPrefix + "_add", r2, r2, r2),
      c.call(f2mPrefix + "_add", AUX, r2, r2),
      // z3 = 3 * t4 - 2 * z3
      c.call(f2mPrefix + "_sub", t4, x3, r3),
      c.call(f2mPrefix + "_add", r3, r3, r3),
      c.call(f2mPrefix + "_add", t4, r3, r3),
      // For C
      // z4 = 3 * t2 - 2 * z4
      c.call(f2mPrefix + "_sub", t2, x4, r4),
      c.call(f2mPrefix + "_add", r4, r4, r4),
      c.call(f2mPrefix + "_add", t2, r4, r4),
      // z5 = 3 * t3 + 2 * z5
      c.call(f2mPrefix + "_add", t3, x5, r5),
      c.call(f2mPrefix + "_add", r5, r5, r5),
      c.call(f2mPrefix + "_add", t3, r5, r5)
    );
  }
  function buildCyclotomicExp(exponent, isExpNegative, fnName) {
    const exponentNafBytes = naf2(exponent).map((b) => b == -1 ? 255 : b);
    const pExponentNafBytes = module.alloc(exponentNafBytes);
    const f = module.addFunction(prefix + "__cyclotomicExp_" + fnName);
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    f.addLocal("bit", "i32");
    f.addLocal("i", "i32");
    const c = f.getCodeBuilder();
    const x = c.getLocal("x");
    const res = c.getLocal("r");
    const inverse = c.i32_const(module.alloc(ftsize));
    f.addCode(
      c.call(ftmPrefix + "_conjugate", x, inverse),
      c.call(ftmPrefix + "_one", res),
      c.if(
        c.teeLocal("bit", c.i32_load8_s(c.i32_const(exponentNafBytes.length - 1), pExponentNafBytes)),
        c.if(
          c.i32_eq(
            c.getLocal("bit"),
            c.i32_const(1)
          ),
          c.call(ftmPrefix + "_mul", res, x, res),
          c.call(ftmPrefix + "_mul", res, inverse, res)
        )
      ),
      c.setLocal("i", c.i32_const(exponentNafBytes.length - 2)),
      c.block(c.loop(
        c.call(prefix + "__cyclotomicSquare", res, res),
        c.if(
          c.teeLocal("bit", c.i32_load8_s(c.getLocal("i"), pExponentNafBytes)),
          c.if(
            c.i32_eq(
              c.getLocal("bit"),
              c.i32_const(1)
            ),
            c.call(ftmPrefix + "_mul", res, x, res),
            c.call(ftmPrefix + "_mul", res, inverse, res)
          )
        ),
        c.br_if(1, c.i32_eqz(c.getLocal("i"))),
        c.setLocal("i", c.i32_sub(c.getLocal("i"), c.i32_const(1))),
        c.br(0)
      ))
    );
    if (isExpNegative) {
      f.addCode(
        c.call(ftmPrefix + "_conjugate", res, res)
      );
    }
  }
  function buildFinalExponentiation() {
    buildCyclotomicSquare();
    buildCyclotomicExp(finalExpZ, finalExpIsNegative, "w0");
    const f = module.addFunction(prefix + "_finalExponentiation");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const elt = c.getLocal("x");
    const res = c.getLocal("r");
    const t0 = c.i32_const(module.alloc(ftsize));
    const t1 = c.i32_const(module.alloc(ftsize));
    const t2 = c.i32_const(module.alloc(ftsize));
    const t3 = c.i32_const(module.alloc(ftsize));
    const t4 = c.i32_const(module.alloc(ftsize));
    const t5 = c.i32_const(module.alloc(ftsize));
    const t6 = c.i32_const(module.alloc(ftsize));
    f.addCode(
      // let mut t0 = f.frobenius_map(6)
      c.call(ftmPrefix + "_frobeniusMap6", elt, t0),
      // let t1 = f.invert()
      c.call(ftmPrefix + "_inverse", elt, t1),
      // let mut t2 = t0 * t1;
      c.call(ftmPrefix + "_mul", t0, t1, t2),
      // t1 = t2.clone();
      c.call(ftmPrefix + "_copy", t2, t1),
      // t2 = t2.frobenius_map().frobenius_map();
      c.call(ftmPrefix + "_frobeniusMap2", t2, t2),
      // t2 *= t1;
      c.call(ftmPrefix + "_mul", t2, t1, t2),
      // t1 = cyclotomic_square(t2).conjugate();
      c.call(prefix + "__cyclotomicSquare", t2, t1),
      c.call(ftmPrefix + "_conjugate", t1, t1),
      // let mut t3 = cycolotomic_exp(t2);
      c.call(prefix + "__cyclotomicExp_w0", t2, t3),
      // let mut t4 = cyclotomic_square(t3);
      c.call(prefix + "__cyclotomicSquare", t3, t4),
      // let mut t5 = t1 * t3;
      c.call(ftmPrefix + "_mul", t1, t3, t5),
      // t1 = cycolotomic_exp(t5);
      c.call(prefix + "__cyclotomicExp_w0", t5, t1),
      // t0 = cycolotomic_exp(t1);
      c.call(prefix + "__cyclotomicExp_w0", t1, t0),
      // let mut t6 = cycolotomic_exp(t0);
      c.call(prefix + "__cyclotomicExp_w0", t0, t6),
      // t6 *= t4;
      c.call(ftmPrefix + "_mul", t6, t4, t6),
      // t4 = cycolotomic_exp(t6);
      c.call(prefix + "__cyclotomicExp_w0", t6, t4),
      // t5 = t5.conjugate();
      c.call(ftmPrefix + "_conjugate", t5, t5),
      // t4 *= t5 * t2;
      c.call(ftmPrefix + "_mul", t4, t5, t4),
      c.call(ftmPrefix + "_mul", t4, t2, t4),
      // t5 = t2.conjugate();
      c.call(ftmPrefix + "_conjugate", t2, t5),
      // t1 *= t2;
      c.call(ftmPrefix + "_mul", t1, t2, t1),
      // t1 = t1.frobenius_map().frobenius_map().frobenius_map();
      c.call(ftmPrefix + "_frobeniusMap3", t1, t1),
      // t6 *= t5;
      c.call(ftmPrefix + "_mul", t6, t5, t6),
      // t6 = t6.frobenius_map();
      c.call(ftmPrefix + "_frobeniusMap1", t6, t6),
      // t3 *= t0;
      c.call(ftmPrefix + "_mul", t3, t0, t3),
      // t3 = t3.frobenius_map().frobenius_map();
      c.call(ftmPrefix + "_frobeniusMap2", t3, t3),
      // t3 *= t1;
      c.call(ftmPrefix + "_mul", t3, t1, t3),
      // t3 *= t6;
      c.call(ftmPrefix + "_mul", t3, t6, t3),
      // f = t3 * t4;
      c.call(ftmPrefix + "_mul", t3, t4, res)
    );
  }
  function buildFinalExponentiationOld() {
    const f = module.addFunction(prefix + "_finalExponentiationOld");
    f.addParam("x", "i32");
    f.addParam("r", "i32");
    const exponent = 322277361516934140462891564586510139908379969514828494218366688025288661041104682794998680497580008899973249814104447692778988208376779573819485263026159588510513834876303014016798809919343532899164848730280942609956670917565618115867287399623286813270357901731510188149934363360381614501334086825442271920079363289954510565375378443704372994881406797882676971082200626541916413184642520269678897559532260949334760604962086348898118982248842634379637598665468817769075878555493752214492790122785850202957575200176084204422751485957336465472324810982833638490904279282696134323072515220044451592646885410572234451732790590013479358343841220074174848221722017083597872017638514103174122784843925578370430843522959600095676285723737049438346544753168912974976791528535276317256904336520179281145394686565050419250614107803233314658825463117900250701199181529205942363159325765991819433914303908860460720581408201373164047773794825411011922305820065611121544561808414055302212057471395719432072209245600258134364584636810093520285711072578721435517884103526483832733289802426157301542744476740008494780363354305116978805620671467071400711358839553375340724899735460480144599782014906586543813292157922220645089192130209334926661588737007768565838519456601560804957985667880395221049249803753582637708560n;
    const pExponent = module.alloc(utils$1.bigInt2BytesLE(exponent, 544));
    const c = f.getCodeBuilder();
    f.addCode(
      c.call(ftmPrefix + "_exp", c.getLocal("x"), c.i32_const(pExponent), c.i32_const(544), c.getLocal("r"))
    );
  }
  const pPreP = module.alloc(prePSize);
  const pPreQ = module.alloc(preQSize);
  function buildPairingEquation(nPairings) {
    const f = module.addFunction(prefix + "_pairingEq" + nPairings);
    for (let i = 0; i < nPairings; i++) {
      f.addParam("p_" + i, "i32");
      f.addParam("q_" + i, "i32");
    }
    f.addParam("c", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    const resT = c.i32_const(module.alloc(ftsize));
    const auxT = c.i32_const(module.alloc(ftsize));
    f.addCode(c.call(ftmPrefix + "_one", resT));
    for (let i = 0; i < nPairings; i++) {
      f.addCode(c.call(prefix + "_prepareG1", c.getLocal("p_" + i), c.i32_const(pPreP)));
      f.addCode(c.call(prefix + "_prepareG2", c.getLocal("q_" + i), c.i32_const(pPreQ)));
      f.addCode(
        c.if(
          c.i32_eqz(c.call(g1mPrefix + "_inGroupAffine", c.i32_const(pPreP))),
          c.ret(c.i32_const(0))
        ),
        c.if(
          c.i32_eqz(c.call(g2mPrefix + "_inGroupAffine", c.i32_const(pPreQ))),
          c.ret(c.i32_const(0))
        )
      );
      f.addCode(c.call(prefix + "_millerLoop", c.i32_const(pPreP), c.i32_const(pPreQ), auxT));
      f.addCode(c.call(ftmPrefix + "_mul", resT, auxT, resT));
    }
    f.addCode(c.call(prefix + "_finalExponentiation", resT, resT));
    f.addCode(c.call(ftmPrefix + "_eq", resT, c.getLocal("c")));
  }
  function buildPairing2() {
    const f = module.addFunction(prefix + "_pairing");
    f.addParam("p", "i32");
    f.addParam("q", "i32");
    f.addParam("r", "i32");
    const c = f.getCodeBuilder();
    const resT = c.i32_const(module.alloc(ftsize));
    f.addCode(c.call(prefix + "_prepareG1", c.getLocal("p"), c.i32_const(pPreP)));
    f.addCode(c.call(prefix + "_prepareG2", c.getLocal("q"), c.i32_const(pPreQ)));
    f.addCode(c.call(prefix + "_millerLoop", c.i32_const(pPreP), c.i32_const(pPreQ), resT));
    f.addCode(c.call(prefix + "_finalExponentiation", resT, c.getLocal("r")));
  }
  function buildInGroupG2() {
    const f = module.addFunction(g2mPrefix + "_inGroupAffine");
    f.addParam("p", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    const WINV = [
      2001204777610833696708894912867952078278441409969503942666029068062015825245418932221343814564507832018947136279894n,
      2001204777610833696708894912867952078278441409969503942666029068062015825245418932221343814564507832018947136279893n
    ];
    const FROB2X = 4002409555221667392624310435006688643935503118305586438271171395842971157480381377015405980053539358417135540939436n;
    const FROB3Y = [
      2973677408986561043442465346520108879172042883009249989176415018091420807192182638567116318576472649347015917690530n,
      2973677408986561043442465346520108879172042883009249989176415018091420807192182638567116318576472649347015917690530n
    ];
    const wInv = c.i32_const(module.alloc([
      ...utils$1.bigInt2BytesLE(toMontgomery(WINV[0]), n8q),
      ...utils$1.bigInt2BytesLE(toMontgomery(WINV[1]), n8q)
    ]));
    const frob2X = c.i32_const(module.alloc(utils$1.bigInt2BytesLE(toMontgomery(FROB2X), n8q)));
    const frob3Y = c.i32_const(module.alloc([
      ...utils$1.bigInt2BytesLE(toMontgomery(FROB3Y[0]), n8q),
      ...utils$1.bigInt2BytesLE(toMontgomery(FROB3Y[1]), n8q)
    ]));
    const z = c.i32_const(module.alloc(utils$1.bigInt2BytesLE(finalExpZ, 8)));
    const px = c.getLocal("p");
    const py = c.i32_add(c.getLocal("p"), c.i32_const(f2size));
    const aux = c.i32_const(module.alloc(f1size));
    const x_winv = c.i32_const(module.alloc(f2size));
    const y_winv = c.i32_const(module.alloc(f2size));
    const pf2 = module.alloc(f2size * 2);
    const f2 = c.i32_const(pf2);
    const f2x = c.i32_const(pf2);
    const f2x_c1 = c.i32_const(pf2);
    const f2x_c2 = c.i32_const(pf2 + f1size);
    const f2y = c.i32_const(pf2 + f2size);
    const f2y_c1 = c.i32_const(pf2 + f2size);
    const f2y_c2 = c.i32_const(pf2 + f2size + f1size);
    const pf3 = module.alloc(f2size * 3);
    const f3 = c.i32_const(pf3);
    const f3x = c.i32_const(pf3);
    const f3x_c1 = c.i32_const(pf3);
    const f3x_c2 = c.i32_const(pf3 + f1size);
    const f3y = c.i32_const(pf3 + f2size);
    const f3y_c1 = c.i32_const(pf3 + f2size);
    const f3y_c2 = c.i32_const(pf3 + f2size + f1size);
    const f3z = c.i32_const(pf3 + f2size * 2);
    f.addCode(
      c.if(
        c.call(g2mPrefix + "_isZeroAffine", c.getLocal("p")),
        c.ret(c.i32_const(1))
      ),
      c.if(
        c.i32_eqz(c.call(g2mPrefix + "_inCurveAffine", c.getLocal("p"))),
        c.ret(c.i32_const(0))
      ),
      c.call(f2mPrefix + "_mul", px, wInv, x_winv),
      c.call(f2mPrefix + "_mul", py, wInv, y_winv),
      c.call(f2mPrefix + "_mul1", x_winv, frob2X, f2x),
      c.call(f2mPrefix + "_neg", y_winv, f2y),
      c.call(f2mPrefix + "_neg", x_winv, f3x),
      c.call(f2mPrefix + "_mul", y_winv, frob3Y, f3y),
      c.call(f1mPrefix + "_sub", f2x_c1, f2x_c2, aux),
      c.call(f1mPrefix + "_add", f2x_c1, f2x_c2, f2x_c2),
      c.call(f1mPrefix + "_copy", aux, f2x_c1),
      c.call(f1mPrefix + "_sub", f2y_c1, f2y_c2, aux),
      c.call(f1mPrefix + "_add", f2y_c1, f2y_c2, f2y_c2),
      c.call(f1mPrefix + "_copy", aux, f2y_c1),
      c.call(f1mPrefix + "_add", f3x_c1, f3x_c2, aux),
      c.call(f1mPrefix + "_sub", f3x_c1, f3x_c2, f3x_c2),
      c.call(f1mPrefix + "_copy", aux, f3x_c1),
      c.call(f1mPrefix + "_sub", f3y_c2, f3y_c1, aux),
      c.call(f1mPrefix + "_add", f3y_c1, f3y_c2, f3y_c2),
      c.call(f1mPrefix + "_copy", aux, f3y_c1),
      c.call(f2mPrefix + "_one", f3z),
      c.call(g2mPrefix + "_timesScalar", f3, z, c.i32_const(8), f3),
      c.call(g2mPrefix + "_addMixed", f3, f2, f3),
      c.ret(
        c.call(g2mPrefix + "_eqMixed", f3, c.getLocal("p"))
      )
    );
    const fInGroup = module.addFunction(g2mPrefix + "_inGroup");
    fInGroup.addParam("pIn", "i32");
    fInGroup.setReturnType("i32");
    const c2 = fInGroup.getCodeBuilder();
    const aux2 = c2.i32_const(module.alloc(f2size * 2));
    fInGroup.addCode(
      c2.call(g2mPrefix + "_toAffine", c2.getLocal("pIn"), aux2),
      c2.ret(
        c2.call(g2mPrefix + "_inGroupAffine", aux2)
      )
    );
  }
  function buildInGroupG1() {
    const f = module.addFunction(g1mPrefix + "_inGroupAffine");
    f.addParam("p", "i32");
    f.setReturnType("i32");
    const c = f.getCodeBuilder();
    const BETA = 4002409555221667392624310435006688643935503118305586438271171395842971157480381377015405980053539358417135540939436n;
    const BETA2 = 793479390729215512621379701633421447060886740281060493010456487427281649075476305620758731620350n;
    const Z2M1D3 = (finalExpZ * finalExpZ - 1n) / 3n;
    const beta = c.i32_const(module.alloc(utils$1.bigInt2BytesLE(toMontgomery(BETA), n8q)));
    const beta2 = c.i32_const(module.alloc(utils$1.bigInt2BytesLE(toMontgomery(BETA2), n8q)));
    const z2m1d3 = c.i32_const(module.alloc(utils$1.bigInt2BytesLE(Z2M1D3, 16)));
    const px = c.getLocal("p");
    const py = c.i32_add(c.getLocal("p"), c.i32_const(f1size));
    const psp = module.alloc(f1size * 3);
    const sp = c.i32_const(psp);
    const spx = c.i32_const(psp);
    const spy = c.i32_const(psp + f1size);
    const ps2p = module.alloc(f1size * 2);
    const s2p = c.i32_const(ps2p);
    const s2px = c.i32_const(ps2p);
    const s2py = c.i32_const(ps2p + f1size);
    f.addCode(
      c.if(
        c.call(g1mPrefix + "_isZeroAffine", c.getLocal("p")),
        c.ret(c.i32_const(1))
      ),
      c.if(
        c.i32_eqz(c.call(g1mPrefix + "_inCurveAffine", c.getLocal("p"))),
        c.ret(c.i32_const(0))
      ),
      c.call(f1mPrefix + "_mul", px, beta, spx),
      c.call(f1mPrefix + "_copy", py, spy),
      c.call(f1mPrefix + "_mul", px, beta2, s2px),
      c.call(f1mPrefix + "_copy", py, s2py),
      c.call(g1mPrefix + "_doubleAffine", sp, sp),
      c.call(g1mPrefix + "_subMixed", sp, c.getLocal("p"), sp),
      c.call(g1mPrefix + "_subMixed", sp, s2p, sp),
      c.call(g1mPrefix + "_timesScalar", sp, z2m1d3, c.i32_const(16), sp),
      c.ret(
        c.call(g1mPrefix + "_eqMixed", sp, s2p)
      )
    );
    const fInGroup = module.addFunction(g1mPrefix + "_inGroup");
    fInGroup.addParam("pIn", "i32");
    fInGroup.setReturnType("i32");
    const c2 = fInGroup.getCodeBuilder();
    const aux2 = c2.i32_const(module.alloc(f1size * 2));
    fInGroup.addCode(
      c2.call(g1mPrefix + "_toAffine", c2.getLocal("pIn"), aux2),
      c2.ret(
        c2.call(g1mPrefix + "_inGroupAffine", aux2)
      )
    );
  }
  for (let i = 0; i < 10; i++) {
    buildFrobeniusMap(i);
    module.exportFunction(ftmPrefix + "_frobeniusMap" + i);
  }
  buildInGroupG1();
  buildInGroupG2();
  buildPrepAddStep();
  buildPrepDoubleStep();
  buildPrepareG1();
  buildPrepareG2();
  buildMillerLoop();
  buildFinalExponentiationOld();
  buildFinalExponentiation();
  for (let i = 1; i <= 5; i++) {
    buildPairingEquation(i);
    module.exportFunction(prefix + "_pairingEq" + i);
  }
  buildPairing2();
  module.exportFunction(prefix + "_pairing");
  module.exportFunction(prefix + "_prepareG1");
  module.exportFunction(prefix + "_prepareG2");
  module.exportFunction(prefix + "_millerLoop");
  module.exportFunction(prefix + "_finalExponentiation");
  module.exportFunction(prefix + "_finalExponentiationOld");
  module.exportFunction(prefix + "__cyclotomicSquare");
  module.exportFunction(prefix + "__cyclotomicExp_w0");
  module.exportFunction(f6mPrefix + "_mul1");
  module.exportFunction(f6mPrefix + "_mul01");
  module.exportFunction(ftmPrefix + "_mul014");
  module.exportFunction(g1mPrefix + "_inGroupAffine");
  module.exportFunction(g1mPrefix + "_inGroup");
  module.exportFunction(g2mPrefix + "_inGroupAffine");
  module.exportFunction(g2mPrefix + "_inGroup");
};
var buildBn128$1 = build_bn128;
var buildBls12381$1 = build_bls12381;
function stringifyBigInts(o) {
  if (typeof o == "bigint" || o.eq !== void 0) {
    return o.toString(10);
  } else if (o instanceof Uint8Array) {
    return fromRprLE(o, 0);
  } else if (Array.isArray(o)) {
    return o.map(stringifyBigInts);
  } else if (typeof o == "object") {
    const res = {};
    const keys = Object.keys(o);
    keys.forEach((k) => {
      res[k] = stringifyBigInts(o[k]);
    });
    return res;
  } else {
    return o;
  }
}
function unstringifyBigInts(o) {
  if (typeof o == "string" && /^[0-9]+$/.test(o)) {
    return BigInt(o);
  } else if (typeof o == "string" && /^0x[0-9a-fA-F]+$/.test(o)) {
    return BigInt(o);
  } else if (Array.isArray(o)) {
    return o.map(unstringifyBigInts);
  } else if (typeof o == "object") {
    if (o === null) return null;
    const res = {};
    const keys = Object.keys(o);
    keys.forEach((k) => {
      res[k] = unstringifyBigInts(o[k]);
    });
    return res;
  } else {
    return o;
  }
}
function beBuff2int(buff) {
  let res = BigInt(0);
  let i = buff.length;
  let offset = 0;
  const buffV = new DataView(buff.buffer, buff.byteOffset, buff.byteLength);
  while (i > 0) {
    if (i >= 4) {
      i -= 4;
      res += BigInt(buffV.getUint32(i)) << BigInt(offset * 8);
      offset += 4;
    } else if (i >= 2) {
      i -= 2;
      res += BigInt(buffV.getUint16(i)) << BigInt(offset * 8);
      offset += 2;
    } else {
      i -= 1;
      res += BigInt(buffV.getUint8(i)) << BigInt(offset * 8);
      offset += 1;
    }
  }
  return res;
}
function beInt2Buff(n, len) {
  let r = n;
  const buff = new Uint8Array(len);
  const buffV = new DataView(buff.buffer);
  let o = len;
  while (o > 0) {
    if (o - 4 >= 0) {
      o -= 4;
      buffV.setUint32(o, Number(r & BigInt(4294967295)));
      r = r >> BigInt(32);
    } else if (o - 2 >= 0) {
      o -= 2;
      buffV.setUint16(o, Number(r & BigInt(65535)));
      r = r >> BigInt(16);
    } else {
      o -= 1;
      buffV.setUint8(o, Number(r & BigInt(255)));
      r = r >> BigInt(8);
    }
  }
  if (r) {
    throw new Error("Number does not fit in this length");
  }
  return buff;
}
function leBuff2int(buff) {
  let res = BigInt(0);
  let i = 0;
  const buffV = new DataView(buff.buffer, buff.byteOffset, buff.byteLength);
  while (i < buff.length) {
    if (i + 4 <= buff.length) {
      res += BigInt(buffV.getUint32(i, true)) << BigInt(i * 8);
      i += 4;
    } else if (i + 2 <= buff.length) {
      res += BigInt(buffV.getUint16(i, true)) << BigInt(i * 8);
      i += 2;
    } else {
      res += BigInt(buffV.getUint8(i, true)) << BigInt(i * 8);
      i += 1;
    }
  }
  return res;
}
function leInt2Buff(n, len) {
  let r = n;
  if (typeof len === "undefined") {
    len = Math.floor((bitLength$6(n) - 1) / 8) + 1;
    if (len == 0) len = 1;
  }
  const buff = new Uint8Array(len);
  const buffV = new DataView(buff.buffer);
  let o = 0;
  while (o < len) {
    if (o + 4 <= len) {
      buffV.setUint32(o, Number(r & BigInt(4294967295)), true);
      o += 4;
      r = r >> BigInt(32);
    } else if (o + 2 <= len) {
      buffV.setUint16(o, Number(r & BigInt(65535)), true);
      o += 2;
      r = r >> BigInt(16);
    } else {
      buffV.setUint8(o, Number(r & BigInt(255)), true);
      o += 1;
      r = r >> BigInt(8);
    }
  }
  if (r) {
    throw new Error("Number does not fit in this length");
  }
  return buff;
}
function stringifyFElements(F, o) {
  if (typeof o == "bigint" || o.eq !== void 0) {
    return o.toString(10);
  } else if (o instanceof Uint8Array) {
    return F.toString(F.e(o));
  } else if (Array.isArray(o)) {
    return o.map(stringifyFElements.bind(this, F));
  } else if (typeof o == "object") {
    const res = {};
    const keys = Object.keys(o);
    keys.forEach((k) => {
      res[k] = stringifyFElements(F, o[k]);
    });
    return res;
  } else {
    return o;
  }
}
function unstringifyFElements(F, o) {
  if (typeof o == "string" && /^[0-9]+$/.test(o)) {
    return F.e(o);
  } else if (typeof o == "string" && /^0x[0-9a-fA-F]+$/.test(o)) {
    return F.e(o);
  } else if (Array.isArray(o)) {
    return o.map(unstringifyFElements.bind(this, F));
  } else if (typeof o == "object") {
    if (o === null) return null;
    const res = {};
    const keys = Object.keys(o);
    keys.forEach((k) => {
      res[k] = unstringifyFElements(F, o[k]);
    });
    return res;
  } else {
    return o;
  }
}
var _revTable = [];
for (let i = 0; i < 256; i++) {
  _revTable[i] = _revSlow(i, 8);
}
function _revSlow(idx, bits2) {
  let res = 0;
  let a = idx;
  for (let i = 0; i < bits2; i++) {
    res <<= 1;
    res = res | a & 1;
    a >>= 1;
  }
  return res;
}
function bitReverse(idx, bits2) {
  return (_revTable[idx >>> 24] | _revTable[idx >>> 16 & 255] << 8 | _revTable[idx >>> 8 & 255] << 16 | _revTable[idx & 255] << 24) >>> 32 - bits2;
}
function log2(V) {
  return ((V & 4294901760) !== 0 ? (V &= 4294901760, 16) : 0) | ((V & 4278255360) !== 0 ? (V &= 4278255360, 8) : 0) | ((V & 4042322160) !== 0 ? (V &= 4042322160, 4) : 0) | ((V & 3435973836) !== 0 ? (V &= 3435973836, 2) : 0) | (V & 2863311530) !== 0;
}
function buffReverseBits(buff, eSize) {
  const n = buff.byteLength / eSize;
  const bits2 = log2(n);
  if (n != 1 << bits2) {
    throw new Error("Invalid number of pointers");
  }
  for (let i = 0; i < n; i++) {
    const r = bitReverse(i, bits2);
    if (i > r) {
      const tmp = buff.slice(i * eSize, (i + 1) * eSize);
      buff.set(buff.slice(r * eSize, (r + 1) * eSize), i * eSize);
      buff.set(tmp, r * eSize);
    }
  }
}
function array2buffer(arr, sG) {
  const buff = new Uint8Array(sG * arr.length);
  for (let i = 0; i < arr.length; i++) {
    buff.set(arr[i], i * sG);
  }
  return buff;
}
function buffer2array(buff, sG) {
  const n = buff.byteLength / sG;
  const arr = new Array(n);
  for (let i = 0; i < n; i++) {
    arr[i] = buff.slice(i * sG, i * sG + sG);
  }
  return arr;
}
var _utils = /* @__PURE__ */ Object.freeze({
  __proto__: null,
  array2buffer,
  beBuff2int,
  beInt2Buff,
  bitReverse,
  buffReverseBits,
  buffer2array,
  leBuff2int,
  leInt2Buff,
  log2,
  stringifyBigInts,
  stringifyFElements,
  unstringifyBigInts,
  unstringifyFElements
});
var PAGE_SIZE = 1 << 30;
var BigBuffer = class _BigBuffer {
  constructor(size) {
    this.buffers = [];
    this.byteLength = size;
    for (let i = 0; i < size; i += PAGE_SIZE) {
      const n = Math.min(size - i, PAGE_SIZE);
      this.buffers.push(new Uint8Array(n));
    }
  }
  slice(fr, to) {
    if (to === void 0) to = this.byteLength;
    if (fr === void 0) fr = 0;
    const len = to - fr;
    const firstPage = Math.floor(fr / PAGE_SIZE);
    const lastPage = Math.floor((fr + len - 1) / PAGE_SIZE);
    if (firstPage == lastPage || len == 0)
      return this.buffers[firstPage].slice(fr % PAGE_SIZE, fr % PAGE_SIZE + len);
    let buff;
    let p = firstPage;
    let o = fr % PAGE_SIZE;
    let r = len;
    while (r > 0) {
      const l = o + r > PAGE_SIZE ? PAGE_SIZE - o : r;
      const srcView = new Uint8Array(this.buffers[p].buffer, this.buffers[p].byteOffset + o, l);
      if (l == len) return srcView.slice();
      if (!buff) {
        if (len <= PAGE_SIZE) {
          buff = new Uint8Array(len);
        } else {
          buff = new _BigBuffer(len);
        }
      }
      buff.set(srcView, len - r);
      r = r - l;
      p++;
      o = 0;
    }
    return buff;
  }
  set(buff, offset) {
    if (offset === void 0) offset = 0;
    const len = buff.byteLength;
    if (len == 0) return;
    const firstPage = Math.floor(offset / PAGE_SIZE);
    const lastPage = Math.floor((offset + len - 1) / PAGE_SIZE);
    if (firstPage == lastPage) {
      if (buff instanceof _BigBuffer && buff.buffers.length == 1) {
        return this.buffers[firstPage].set(buff.buffers[0], offset % PAGE_SIZE);
      } else {
        return this.buffers[firstPage].set(buff, offset % PAGE_SIZE);
      }
    }
    let p = firstPage;
    let o = offset % PAGE_SIZE;
    let r = len;
    while (r > 0) {
      const l = o + r > PAGE_SIZE ? PAGE_SIZE - o : r;
      const srcView = buff.slice(len - r, len - r + l);
      const dstView = new Uint8Array(this.buffers[p].buffer, this.buffers[p].byteOffset + o, l);
      dstView.set(srcView);
      r = r - l;
      p++;
      o = 0;
    }
  }
};
function buildBatchConvert(tm, fnName, sIn, sOut) {
  return async function batchConvert(buffIn) {
    const nPoints = Math.floor(buffIn.byteLength / sIn);
    if (nPoints * sIn !== buffIn.byteLength) {
      throw new Error("Invalid buffer size");
    }
    const pointsPerChunk = Math.floor(nPoints / tm.concurrency);
    const opPromises = [];
    for (let i = 0; i < tm.concurrency; i++) {
      let n;
      if (i < tm.concurrency - 1) {
        n = pointsPerChunk;
      } else {
        n = nPoints - i * pointsPerChunk;
      }
      if (n == 0) continue;
      const buffChunk = buffIn.slice(i * pointsPerChunk * sIn, i * pointsPerChunk * sIn + n * sIn);
      const task = [
        { cmd: "ALLOCSET", var: 0, buff: buffChunk },
        { cmd: "ALLOC", var: 1, len: sOut * n },
        { cmd: "CALL", fnName, params: [
          { var: 0 },
          { val: n },
          { var: 1 }
        ] },
        { cmd: "GET", out: 0, var: 1, len: sOut * n }
      ];
      opPromises.push(
        tm.queueAction(task)
      );
    }
    const result = await Promise.all(opPromises);
    let fullBuffOut;
    if (buffIn instanceof BigBuffer) {
      fullBuffOut = new BigBuffer(nPoints * sOut);
    } else {
      fullBuffOut = new Uint8Array(nPoints * sOut);
    }
    let p = 0;
    for (let i = 0; i < result.length; i++) {
      fullBuffOut.set(result[i][0], p);
      p += result[i][0].byteLength;
    }
    return fullBuffOut;
  };
}
var WasmField1 = class {
  constructor(tm, prefix, n8, p) {
    this.tm = tm;
    this.prefix = prefix;
    this.p = p;
    this.n8 = n8;
    this.type = "F1";
    this.m = 1;
    this.half = shiftRight(p, one);
    this.bitLength = bitLength$6(p);
    this.mask = sub(shiftLeft(one, this.bitLength), one);
    this.pOp1 = tm.alloc(n8);
    this.pOp2 = tm.alloc(n8);
    this.pOp3 = tm.alloc(n8);
    this.tm.instance.exports[prefix + "_zero"](this.pOp1);
    this.zero = this.tm.getBuff(this.pOp1, this.n8);
    this.tm.instance.exports[prefix + "_one"](this.pOp1);
    this.one = this.tm.getBuff(this.pOp1, this.n8);
    this.negone = this.neg(this.one);
    this.two = this.add(this.one, this.one);
    this.n64 = Math.floor(n8 / 8);
    this.n32 = Math.floor(n8 / 4);
    if (this.n64 * 8 != this.n8) {
      throw new Error("n8 must be a multiple of 8");
    }
    this.half = shiftRight(this.p, one);
    this.nqr = this.two;
    let r = this.exp(this.nqr, this.half);
    while (!this.eq(r, this.negone)) {
      this.nqr = this.add(this.nqr, this.one);
      r = this.exp(this.nqr, this.half);
    }
    this.shift = this.mul(this.nqr, this.nqr);
    this.shiftInv = this.inv(this.shift);
    this.s = 0;
    let t = sub(this.p, one);
    while (!isOdd$5(t)) {
      this.s = this.s + 1;
      t = shiftRight(t, one);
    }
    this.w = [];
    this.w[this.s] = this.exp(this.nqr, t);
    for (let i = this.s - 1; i >= 0; i--) {
      this.w[i] = this.square(this.w[i + 1]);
    }
    if (!this.eq(this.w[0], this.one)) {
      throw new Error("Error calculating roots of unity");
    }
    this.batchToMontgomery = buildBatchConvert(tm, prefix + "_batchToMontgomery", this.n8, this.n8);
    this.batchFromMontgomery = buildBatchConvert(tm, prefix + "_batchFromMontgomery", this.n8, this.n8);
  }
  op2(opName, a, b) {
    this.tm.setBuff(this.pOp1, a);
    this.tm.setBuff(this.pOp2, b);
    this.tm.instance.exports[this.prefix + opName](this.pOp1, this.pOp2, this.pOp3);
    return this.tm.getBuff(this.pOp3, this.n8);
  }
  op2Bool(opName, a, b) {
    this.tm.setBuff(this.pOp1, a);
    this.tm.setBuff(this.pOp2, b);
    return !!this.tm.instance.exports[this.prefix + opName](this.pOp1, this.pOp2);
  }
  op1(opName, a) {
    this.tm.setBuff(this.pOp1, a);
    this.tm.instance.exports[this.prefix + opName](this.pOp1, this.pOp3);
    return this.tm.getBuff(this.pOp3, this.n8);
  }
  op1Bool(opName, a) {
    this.tm.setBuff(this.pOp1, a);
    return !!this.tm.instance.exports[this.prefix + opName](this.pOp1, this.pOp3);
  }
  add(a, b) {
    return this.op2("_add", a, b);
  }
  eq(a, b) {
    return this.op2Bool("_eq", a, b);
  }
  isZero(a) {
    return this.op1Bool("_isZero", a);
  }
  sub(a, b) {
    return this.op2("_sub", a, b);
  }
  neg(a) {
    return this.op1("_neg", a);
  }
  inv(a) {
    return this.op1("_inverse", a);
  }
  toMontgomery(a) {
    return this.op1("_toMontgomery", a);
  }
  fromMontgomery(a) {
    return this.op1("_fromMontgomery", a);
  }
  mul(a, b) {
    return this.op2("_mul", a, b);
  }
  div(a, b) {
    this.tm.setBuff(this.pOp1, a);
    this.tm.setBuff(this.pOp2, b);
    this.tm.instance.exports[this.prefix + "_inverse"](this.pOp2, this.pOp2);
    this.tm.instance.exports[this.prefix + "_mul"](this.pOp1, this.pOp2, this.pOp3);
    return this.tm.getBuff(this.pOp3, this.n8);
  }
  square(a) {
    return this.op1("_square", a);
  }
  isSquare(a) {
    return this.op1Bool("_isSquare", a);
  }
  sqrt(a) {
    return this.op1("_sqrt", a);
  }
  exp(a, b) {
    if (!(b instanceof Uint8Array)) {
      b = toLEBuff(e(b));
    }
    this.tm.setBuff(this.pOp1, a);
    this.tm.setBuff(this.pOp2, b);
    this.tm.instance.exports[this.prefix + "_exp"](this.pOp1, this.pOp2, b.byteLength, this.pOp3);
    return this.tm.getBuff(this.pOp3, this.n8);
  }
  isNegative(a) {
    return this.op1Bool("_isNegative", a);
  }
  e(a, b) {
    if (a instanceof Uint8Array) return a;
    let ra = e(a, b);
    if (isNegative$4(ra)) {
      ra = neg(ra);
      if (gt(ra, this.p)) {
        ra = mod(ra, this.p);
      }
      ra = sub(this.p, ra);
    } else {
      if (gt(ra, this.p)) {
        ra = mod(ra, this.p);
      }
    }
    const buff = leInt2Buff(ra, this.n8);
    return this.toMontgomery(buff);
  }
  toString(a, radix) {
    const an = this.fromMontgomery(a);
    const s = fromRprLE(an, 0);
    return toString(s, radix);
  }
  fromRng(rng) {
    let v;
    const buff = new Uint8Array(this.n8);
    do {
      v = zero;
      for (let i = 0; i < this.n64; i++) {
        v = add(v, shiftLeft(rng.nextU64(), 64 * i));
      }
      v = band(v, this.mask);
    } while (geq(v, this.p));
    toRprLE(buff, 0, v, this.n8);
    return buff;
  }
  random() {
    return this.fromRng(getThreadRng());
  }
  toObject(a) {
    const an = this.fromMontgomery(a);
    return fromRprLE(an, 0);
  }
  fromObject(a) {
    const buff = new Uint8Array(this.n8);
    toRprLE(buff, 0, a, this.n8);
    return this.toMontgomery(buff);
  }
  toRprLE(buff, offset, a) {
    buff.set(this.fromMontgomery(a), offset);
  }
  toRprBE(buff, offset, a) {
    const buff2 = this.fromMontgomery(a);
    for (let i = 0; i < this.n8 / 2; i++) {
      const aux = buff2[i];
      buff2[i] = buff2[this.n8 - 1 - i];
      buff2[this.n8 - 1 - i] = aux;
    }
    buff.set(buff2, offset);
  }
  fromRprLE(buff, offset) {
    offset = offset || 0;
    const res = buff.slice(offset, offset + this.n8);
    return this.toMontgomery(res);
  }
  async batchInverse(buffIn) {
    let returnArray = false;
    const sIn = this.n8;
    const sOut = this.n8;
    if (Array.isArray(buffIn)) {
      buffIn = array2buffer(buffIn, sIn);
      returnArray = true;
    } else {
      buffIn = buffIn.slice(0, buffIn.byteLength);
    }
    const nPoints = Math.floor(buffIn.byteLength / sIn);
    if (nPoints * sIn !== buffIn.byteLength) {
      throw new Error("Invalid buffer size");
    }
    const pointsPerChunk = Math.floor(nPoints / this.tm.concurrency);
    const opPromises = [];
    for (let i = 0; i < this.tm.concurrency; i++) {
      let n;
      if (i < this.tm.concurrency - 1) {
        n = pointsPerChunk;
      } else {
        n = nPoints - i * pointsPerChunk;
      }
      if (n == 0) continue;
      const buffChunk = buffIn.slice(i * pointsPerChunk * sIn, i * pointsPerChunk * sIn + n * sIn);
      const task = [
        { cmd: "ALLOCSET", var: 0, buff: buffChunk },
        { cmd: "ALLOC", var: 1, len: sOut * n },
        { cmd: "CALL", fnName: this.prefix + "_batchInverse", params: [
          { var: 0 },
          { val: sIn },
          { val: n },
          { var: 1 },
          { val: sOut }
        ] },
        { cmd: "GET", out: 0, var: 1, len: sOut * n }
      ];
      opPromises.push(
        this.tm.queueAction(task)
      );
    }
    const result = await Promise.all(opPromises);
    let fullBuffOut;
    if (buffIn instanceof BigBuffer) {
      fullBuffOut = new BigBuffer(nPoints * sOut);
    } else {
      fullBuffOut = new Uint8Array(nPoints * sOut);
    }
    let p = 0;
    for (let i = 0; i < result.length; i++) {
      fullBuffOut.set(result[i][0], p);
      p += result[i][0].byteLength;
    }
    if (returnArray) {
      return buffer2array(fullBuffOut, sOut);
    } else {
      return fullBuffOut;
    }
  }
};
var WasmField2 = class {
  constructor(tm, prefix, F) {
    this.tm = tm;
    this.prefix = prefix;
    this.F = F;
    this.type = "F2";
    this.m = F.m * 2;
    this.n8 = this.F.n8 * 2;
    this.n32 = this.F.n32 * 2;
    this.n64 = this.F.n64 * 2;
    this.pOp1 = tm.alloc(F.n8 * 2);
    this.pOp2 = tm.alloc(F.n8 * 2);
    this.pOp3 = tm.alloc(F.n8 * 2);
    this.tm.instance.exports[prefix + "_zero"](this.pOp1);
    this.zero = tm.getBuff(this.pOp1, this.n8);
    this.tm.instance.exports[prefix + "_one"](this.pOp1);
    this.one = tm.getBuff(this.pOp1, this.n8);
    this.negone = this.neg(this.one);
    this.two = this.add(this.one, this.one);
  }
  op2(opName, a, b) {
    this.tm.setBuff(this.pOp1, a);
    this.tm.setBuff(this.pOp2, b);
    this.tm.instance.exports[this.prefix + opName](this.pOp1, this.pOp2, this.pOp3);
    return this.tm.getBuff(this.pOp3, this.n8);
  }
  op2Bool(opName, a, b) {
    this.tm.setBuff(this.pOp1, a);
    this.tm.setBuff(this.pOp2, b);
    return !!this.tm.instance.exports[this.prefix + opName](this.pOp1, this.pOp2);
  }
  op1(opName, a) {
    this.tm.setBuff(this.pOp1, a);
    this.tm.instance.exports[this.prefix + opName](this.pOp1, this.pOp3);
    return this.tm.getBuff(this.pOp3, this.n8);
  }
  op1Bool(opName, a) {
    this.tm.setBuff(this.pOp1, a);
    return !!this.tm.instance.exports[this.prefix + opName](this.pOp1, this.pOp3);
  }
  add(a, b) {
    return this.op2("_add", a, b);
  }
  eq(a, b) {
    return this.op2Bool("_eq", a, b);
  }
  isZero(a) {
    return this.op1Bool("_isZero", a);
  }
  sub(a, b) {
    return this.op2("_sub", a, b);
  }
  neg(a) {
    return this.op1("_neg", a);
  }
  inv(a) {
    return this.op1("_inverse", a);
  }
  isNegative(a) {
    return this.op1Bool("_isNegative", a);
  }
  toMontgomery(a) {
    return this.op1("_toMontgomery", a);
  }
  fromMontgomery(a) {
    return this.op1("_fromMontgomery", a);
  }
  mul(a, b) {
    return this.op2("_mul", a, b);
  }
  mul1(a, b) {
    return this.op2("_mul1", a, b);
  }
  div(a, b) {
    this.tm.setBuff(this.pOp1, a);
    this.tm.setBuff(this.pOp2, b);
    this.tm.instance.exports[this.prefix + "_inverse"](this.pOp2, this.pOp2);
    this.tm.instance.exports[this.prefix + "_mul"](this.pOp1, this.pOp2, this.pOp3);
    return this.tm.getBuff(this.pOp3, this.n8);
  }
  square(a) {
    return this.op1("_square", a);
  }
  isSquare(a) {
    return this.op1Bool("_isSquare", a);
  }
  sqrt(a) {
    return this.op1("_sqrt", a);
  }
  exp(a, b) {
    if (!(b instanceof Uint8Array)) {
      b = toLEBuff(e(b));
    }
    this.tm.setBuff(this.pOp1, a);
    this.tm.setBuff(this.pOp2, b);
    this.tm.instance.exports[this.prefix + "_exp"](this.pOp1, this.pOp2, b.byteLength, this.pOp3);
    return this.tm.getBuff(this.pOp3, this.n8);
  }
  e(a, b) {
    if (a instanceof Uint8Array) return a;
    if (Array.isArray(a) && a.length == 2) {
      const c1 = this.F.e(a[0], b);
      const c2 = this.F.e(a[1], b);
      const res = new Uint8Array(this.F.n8 * 2);
      res.set(c1);
      res.set(c2, this.F.n8 * 2);
      return res;
    } else {
      throw new Error("invalid F2");
    }
  }
  toString(a, radix) {
    const s1 = this.F.toString(a.slice(0, this.F.n8), radix);
    const s2 = this.F.toString(a.slice(this.F.n8), radix);
    return `[${s1}, ${s2}]`;
  }
  fromRng(rng) {
    const c1 = this.F.fromRng(rng);
    const c2 = this.F.fromRng(rng);
    const res = new Uint8Array(this.F.n8 * 2);
    res.set(c1);
    res.set(c2, this.F.n8);
    return res;
  }
  random() {
    return this.fromRng(getThreadRng());
  }
  toObject(a) {
    const c1 = this.F.toObject(a.slice(0, this.F.n8));
    const c2 = this.F.toObject(a.slice(this.F.n8, this.F.n8 * 2));
    return [c1, c2];
  }
  fromObject(a) {
    const buff = new Uint8Array(this.F.n8 * 2);
    const b1 = this.F.fromObject(a[0]);
    const b2 = this.F.fromObject(a[1]);
    buff.set(b1);
    buff.set(b2, this.F.n8);
    return buff;
  }
  c1(a) {
    return a.slice(0, this.F.n8);
  }
  c2(a) {
    return a.slice(this.F.n8);
  }
};
var WasmField3 = class {
  constructor(tm, prefix, F) {
    this.tm = tm;
    this.prefix = prefix;
    this.F = F;
    this.type = "F3";
    this.m = F.m * 3;
    this.n8 = this.F.n8 * 3;
    this.n32 = this.F.n32 * 3;
    this.n64 = this.F.n64 * 3;
    this.pOp1 = tm.alloc(F.n8 * 3);
    this.pOp2 = tm.alloc(F.n8 * 3);
    this.pOp3 = tm.alloc(F.n8 * 3);
    this.tm.instance.exports[prefix + "_zero"](this.pOp1);
    this.zero = tm.getBuff(this.pOp1, this.n8);
    this.tm.instance.exports[prefix + "_one"](this.pOp1);
    this.one = tm.getBuff(this.pOp1, this.n8);
    this.negone = this.neg(this.one);
    this.two = this.add(this.one, this.one);
  }
  op2(opName, a, b) {
    this.tm.setBuff(this.pOp1, a);
    this.tm.setBuff(this.pOp2, b);
    this.tm.instance.exports[this.prefix + opName](this.pOp1, this.pOp2, this.pOp3);
    return this.tm.getBuff(this.pOp3, this.n8);
  }
  op2Bool(opName, a, b) {
    this.tm.setBuff(this.pOp1, a);
    this.tm.setBuff(this.pOp2, b);
    return !!this.tm.instance.exports[this.prefix + opName](this.pOp1, this.pOp2);
  }
  op1(opName, a) {
    this.tm.setBuff(this.pOp1, a);
    this.tm.instance.exports[this.prefix + opName](this.pOp1, this.pOp3);
    return this.tm.getBuff(this.pOp3, this.n8);
  }
  op1Bool(opName, a) {
    this.tm.setBuff(this.pOp1, a);
    return !!this.tm.instance.exports[this.prefix + opName](this.pOp1, this.pOp3);
  }
  eq(a, b) {
    return this.op2Bool("_eq", a, b);
  }
  isZero(a) {
    return this.op1Bool("_isZero", a);
  }
  add(a, b) {
    return this.op2("_add", a, b);
  }
  sub(a, b) {
    return this.op2("_sub", a, b);
  }
  neg(a) {
    return this.op1("_neg", a);
  }
  inv(a) {
    return this.op1("_inverse", a);
  }
  isNegative(a) {
    return this.op1Bool("_isNegative", a);
  }
  toMontgomery(a) {
    return this.op1("_toMontgomery", a);
  }
  fromMontgomery(a) {
    return this.op1("_fromMontgomery", a);
  }
  mul(a, b) {
    return this.op2("_mul", a, b);
  }
  div(a, b) {
    this.tm.setBuff(this.pOp1, a);
    this.tm.setBuff(this.pOp2, b);
    this.tm.instance.exports[this.prefix + "_inverse"](this.pOp2, this.pOp2);
    this.tm.instance.exports[this.prefix + "_mul"](this.pOp1, this.pOp2, this.pOp3);
    return this.tm.getBuff(this.pOp3, this.n8);
  }
  square(a) {
    return this.op1("_square", a);
  }
  isSquare(a) {
    return this.op1Bool("_isSquare", a);
  }
  sqrt(a) {
    return this.op1("_sqrt", a);
  }
  exp(a, b) {
    if (!(b instanceof Uint8Array)) {
      b = toLEBuff(e(b));
    }
    this.tm.setBuff(this.pOp1, a);
    this.tm.setBuff(this.pOp2, b);
    this.tm.instance.exports[this.prefix + "_exp"](this.pOp1, this.pOp2, b.byteLength, this.pOp3);
    return this.getBuff(this.pOp3, this.n8);
  }
  e(a, b) {
    if (a instanceof Uint8Array) return a;
    if (Array.isArray(a) && a.length == 3) {
      const c1 = this.F.e(a[0], b);
      const c2 = this.F.e(a[1], b);
      const c3 = this.F.e(a[2], b);
      const res = new Uint8Array(this.F.n8 * 3);
      res.set(c1);
      res.set(c2, this.F.n8);
      res.set(c3, this.F.n8 * 2);
      return res;
    } else {
      throw new Error("invalid F3");
    }
  }
  toString(a, radix) {
    const s1 = this.F.toString(a.slice(0, this.F.n8), radix);
    const s2 = this.F.toString(a.slice(this.F.n8, this.F.n8 * 2), radix);
    const s3 = this.F.toString(a.slice(this.F.n8 * 2), radix);
    return `[${s1}, ${s2}, ${s3}]`;
  }
  fromRng(rng) {
    const c1 = this.F.fromRng(rng);
    const c2 = this.F.fromRng(rng);
    const c3 = this.F.fromRng(rng);
    const res = new Uint8Array(this.F.n8 * 3);
    res.set(c1);
    res.set(c2, this.F.n8);
    res.set(c3, this.F.n8 * 2);
    return res;
  }
  random() {
    return this.fromRng(getThreadRng());
  }
  toObject(a) {
    const c1 = this.F.toObject(a.slice(0, this.F.n8));
    const c2 = this.F.toObject(a.slice(this.F.n8, this.F.n8 * 2));
    const c3 = this.F.toObject(a.slice(this.F.n8 * 2, this.F.n8 * 3));
    return [c1, c2, c3];
  }
  fromObject(a) {
    const buff = new Uint8Array(this.F.n8 * 3);
    const b1 = this.F.fromObject(a[0]);
    const b2 = this.F.fromObject(a[1]);
    const b3 = this.F.fromObject(a[2]);
    buff.set(b1);
    buff.set(b2, this.F.n8);
    buff.set(b3, this.F.n8 * 2);
    return buff;
  }
  c1(a) {
    return a.slice(0, this.F.n8);
  }
  c2(a) {
    return a.slice(this.F.n8, this.F.n8 * 2);
  }
  c3(a) {
    return a.slice(this.F.n8 * 2);
  }
};
var WasmCurve = class {
  constructor(tm, prefix, F, pGen, pGb, cofactor) {
    this.tm = tm;
    this.prefix = prefix;
    this.F = F;
    this.pOp1 = tm.alloc(F.n8 * 3);
    this.pOp2 = tm.alloc(F.n8 * 3);
    this.pOp3 = tm.alloc(F.n8 * 3);
    this.tm.instance.exports[prefix + "_zero"](this.pOp1);
    this.zero = this.tm.getBuff(this.pOp1, F.n8 * 3);
    this.tm.instance.exports[prefix + "_zeroAffine"](this.pOp1);
    this.zeroAffine = this.tm.getBuff(this.pOp1, F.n8 * 2);
    this.one = this.tm.getBuff(pGen, F.n8 * 3);
    this.g = this.one;
    this.oneAffine = this.tm.getBuff(pGen, F.n8 * 2);
    this.gAffine = this.oneAffine;
    this.b = this.tm.getBuff(pGb, F.n8);
    if (cofactor) {
      this.cofactor = toLEBuff(cofactor);
    }
    this.negone = this.neg(this.one);
    this.two = this.add(this.one, this.one);
    this.batchLEMtoC = buildBatchConvert(tm, prefix + "_batchLEMtoC", F.n8 * 2, F.n8);
    this.batchLEMtoU = buildBatchConvert(tm, prefix + "_batchLEMtoU", F.n8 * 2, F.n8 * 2);
    this.batchCtoLEM = buildBatchConvert(tm, prefix + "_batchCtoLEM", F.n8, F.n8 * 2);
    this.batchUtoLEM = buildBatchConvert(tm, prefix + "_batchUtoLEM", F.n8 * 2, F.n8 * 2);
    this.batchToJacobian = buildBatchConvert(tm, prefix + "_batchToJacobian", F.n8 * 2, F.n8 * 3);
    this.batchToAffine = buildBatchConvert(tm, prefix + "_batchToAffine", F.n8 * 3, F.n8 * 2);
  }
  op2(opName, a, b) {
    this.tm.setBuff(this.pOp1, a);
    this.tm.setBuff(this.pOp2, b);
    this.tm.instance.exports[this.prefix + opName](this.pOp1, this.pOp2, this.pOp3);
    return this.tm.getBuff(this.pOp3, this.F.n8 * 3);
  }
  op2bool(opName, a, b) {
    this.tm.setBuff(this.pOp1, a);
    this.tm.setBuff(this.pOp2, b);
    return !!this.tm.instance.exports[this.prefix + opName](this.pOp1, this.pOp2, this.pOp3);
  }
  op1(opName, a) {
    this.tm.setBuff(this.pOp1, a);
    this.tm.instance.exports[this.prefix + opName](this.pOp1, this.pOp3);
    return this.tm.getBuff(this.pOp3, this.F.n8 * 3);
  }
  op1Affine(opName, a) {
    this.tm.setBuff(this.pOp1, a);
    this.tm.instance.exports[this.prefix + opName](this.pOp1, this.pOp3);
    return this.tm.getBuff(this.pOp3, this.F.n8 * 2);
  }
  op1Bool(opName, a) {
    this.tm.setBuff(this.pOp1, a);
    return !!this.tm.instance.exports[this.prefix + opName](this.pOp1, this.pOp3);
  }
  add(a, b) {
    if (a.byteLength == this.F.n8 * 3) {
      if (b.byteLength == this.F.n8 * 3) {
        return this.op2("_add", a, b);
      } else if (b.byteLength == this.F.n8 * 2) {
        return this.op2("_addMixed", a, b);
      } else {
        throw new Error("invalid point size");
      }
    } else if (a.byteLength == this.F.n8 * 2) {
      if (b.byteLength == this.F.n8 * 3) {
        return this.op2("_addMixed", b, a);
      } else if (b.byteLength == this.F.n8 * 2) {
        return this.op2("_addAffine", a, b);
      } else {
        throw new Error("invalid point size");
      }
    } else {
      throw new Error("invalid point size");
    }
  }
  sub(a, b) {
    if (a.byteLength == this.F.n8 * 3) {
      if (b.byteLength == this.F.n8 * 3) {
        return this.op2("_sub", a, b);
      } else if (b.byteLength == this.F.n8 * 2) {
        return this.op2("_subMixed", a, b);
      } else {
        throw new Error("invalid point size");
      }
    } else if (a.byteLength == this.F.n8 * 2) {
      if (b.byteLength == this.F.n8 * 3) {
        return this.op2("_subMixed", b, a);
      } else if (b.byteLength == this.F.n8 * 2) {
        return this.op2("_subAffine", a, b);
      } else {
        throw new Error("invalid point size");
      }
    } else {
      throw new Error("invalid point size");
    }
  }
  neg(a) {
    if (a.byteLength == this.F.n8 * 3) {
      return this.op1("_neg", a);
    } else if (a.byteLength == this.F.n8 * 2) {
      return this.op1Affine("_negAffine", a);
    } else {
      throw new Error("invalid point size");
    }
  }
  double(a) {
    if (a.byteLength == this.F.n8 * 3) {
      return this.op1("_double", a);
    } else if (a.byteLength == this.F.n8 * 2) {
      return this.op1("_doubleAffine", a);
    } else {
      throw new Error("invalid point size");
    }
  }
  isZero(a) {
    if (a.byteLength == this.F.n8 * 3) {
      return this.op1Bool("_isZero", a);
    } else if (a.byteLength == this.F.n8 * 2) {
      return this.op1Bool("_isZeroAffine", a);
    } else {
      throw new Error("invalid point size");
    }
  }
  timesScalar(a, s) {
    if (!(s instanceof Uint8Array)) {
      s = toLEBuff(e(s));
    }
    let fnName;
    if (a.byteLength == this.F.n8 * 3) {
      fnName = this.prefix + "_timesScalar";
    } else if (a.byteLength == this.F.n8 * 2) {
      fnName = this.prefix + "_timesScalarAffine";
    } else {
      throw new Error("invalid point size");
    }
    this.tm.setBuff(this.pOp1, a);
    this.tm.setBuff(this.pOp2, s);
    this.tm.instance.exports[fnName](this.pOp1, this.pOp2, s.byteLength, this.pOp3);
    return this.tm.getBuff(this.pOp3, this.F.n8 * 3);
  }
  timesFr(a, s) {
    let fnName;
    if (a.byteLength == this.F.n8 * 3) {
      fnName = this.prefix + "_timesFr";
    } else if (a.byteLength == this.F.n8 * 2) {
      fnName = this.prefix + "_timesFrAffine";
    } else {
      throw new Error("invalid point size");
    }
    this.tm.setBuff(this.pOp1, a);
    this.tm.setBuff(this.pOp2, s);
    this.tm.instance.exports[fnName](this.pOp1, this.pOp2, this.pOp3);
    return this.tm.getBuff(this.pOp3, this.F.n8 * 3);
  }
  eq(a, b) {
    if (a.byteLength == this.F.n8 * 3) {
      if (b.byteLength == this.F.n8 * 3) {
        return this.op2bool("_eq", a, b);
      } else if (b.byteLength == this.F.n8 * 2) {
        return this.op2bool("_eqMixed", a, b);
      } else {
        throw new Error("invalid point size");
      }
    } else if (a.byteLength == this.F.n8 * 2) {
      if (b.byteLength == this.F.n8 * 3) {
        return this.op2bool("_eqMixed", b, a);
      } else if (b.byteLength == this.F.n8 * 2) {
        return this.op2bool("_eqAffine", a, b);
      } else {
        throw new Error("invalid point size");
      }
    } else {
      throw new Error("invalid point size");
    }
  }
  toAffine(a) {
    if (a.byteLength == this.F.n8 * 3) {
      return this.op1Affine("_toAffine", a);
    } else if (a.byteLength == this.F.n8 * 2) {
      return a;
    } else {
      throw new Error("invalid point size");
    }
  }
  toJacobian(a) {
    if (a.byteLength == this.F.n8 * 3) {
      return a;
    } else if (a.byteLength == this.F.n8 * 2) {
      return this.op1("_toJacobian", a);
    } else {
      throw new Error("invalid point size");
    }
  }
  toRprUncompressed(arr, offset, a) {
    this.tm.setBuff(this.pOp1, a);
    if (a.byteLength == this.F.n8 * 3) {
      this.tm.instance.exports[this.prefix + "_toAffine"](this.pOp1, this.pOp1);
    } else if (a.byteLength != this.F.n8 * 2) {
      throw new Error("invalid point size");
    }
    this.tm.instance.exports[this.prefix + "_LEMtoU"](this.pOp1, this.pOp1);
    const res = this.tm.getBuff(this.pOp1, this.F.n8 * 2);
    arr.set(res, offset);
  }
  fromRprUncompressed(arr, offset) {
    const buff = arr.slice(offset, offset + this.F.n8 * 2);
    this.tm.setBuff(this.pOp1, buff);
    this.tm.instance.exports[this.prefix + "_UtoLEM"](this.pOp1, this.pOp1);
    return this.tm.getBuff(this.pOp1, this.F.n8 * 2);
  }
  toRprCompressed(arr, offset, a) {
    this.tm.setBuff(this.pOp1, a);
    if (a.byteLength == this.F.n8 * 3) {
      this.tm.instance.exports[this.prefix + "_toAffine"](this.pOp1, this.pOp1);
    } else if (a.byteLength != this.F.n8 * 2) {
      throw new Error("invalid point size");
    }
    this.tm.instance.exports[this.prefix + "_LEMtoC"](this.pOp1, this.pOp1);
    const res = this.tm.getBuff(this.pOp1, this.F.n8);
    arr.set(res, offset);
  }
  fromRprCompressed(arr, offset) {
    const buff = arr.slice(offset, offset + this.F.n8);
    this.tm.setBuff(this.pOp1, buff);
    this.tm.instance.exports[this.prefix + "_CtoLEM"](this.pOp1, this.pOp2);
    return this.tm.getBuff(this.pOp2, this.F.n8 * 2);
  }
  toUncompressed(a) {
    const buff = new Uint8Array(this.F.n8 * 2);
    this.toRprUncompressed(buff, 0, a);
    return buff;
  }
  toRprLEM(arr, offset, a) {
    if (a.byteLength == this.F.n8 * 2) {
      arr.set(a, offset);
      return;
    } else if (a.byteLength == this.F.n8 * 3) {
      this.tm.setBuff(this.pOp1, a);
      this.tm.instance.exports[this.prefix + "_toAffine"](this.pOp1, this.pOp1);
      const res = this.tm.getBuff(this.pOp1, this.F.n8 * 2);
      arr.set(res, offset);
    } else {
      throw new Error("invalid point size");
    }
  }
  fromRprLEM(arr, offset) {
    offset = offset || 0;
    return arr.slice(offset, offset + this.F.n8 * 2);
  }
  toString(a, radix) {
    if (a.byteLength == this.F.n8 * 3) {
      const x = this.F.toString(a.slice(0, this.F.n8), radix);
      const y = this.F.toString(a.slice(this.F.n8, this.F.n8 * 2), radix);
      const z = this.F.toString(a.slice(this.F.n8 * 2), radix);
      return `[ ${x}, ${y}, ${z} ]`;
    } else if (a.byteLength == this.F.n8 * 2) {
      const x = this.F.toString(a.slice(0, this.F.n8), radix);
      const y = this.F.toString(a.slice(this.F.n8), radix);
      return `[ ${x}, ${y} ]`;
    } else {
      throw new Error("invalid point size");
    }
  }
  isValid(a) {
    if (this.isZero(a)) return true;
    const F = this.F;
    const aa = this.toAffine(a);
    const x = aa.slice(0, this.F.n8);
    const y = aa.slice(this.F.n8, this.F.n8 * 2);
    const x3b = F.add(F.mul(F.square(x), x), this.b);
    const y2 = F.square(y);
    return F.eq(x3b, y2);
  }
  fromRng(rng) {
    const F = this.F;
    let P = [];
    let greatest;
    let x3b;
    do {
      P[0] = F.fromRng(rng);
      greatest = rng.nextBool();
      x3b = F.add(F.mul(F.square(P[0]), P[0]), this.b);
    } while (!F.isSquare(x3b));
    P[1] = F.sqrt(x3b);
    const s = F.isNegative(P[1]);
    if (greatest ^ s) P[1] = F.neg(P[1]);
    let Pbuff = new Uint8Array(this.F.n8 * 2);
    Pbuff.set(P[0]);
    Pbuff.set(P[1], this.F.n8);
    if (this.cofactor) {
      Pbuff = this.timesScalar(Pbuff, this.cofactor);
    }
    return Pbuff;
  }
  toObject(a) {
    if (this.isZero(a)) {
      return [
        this.F.toObject(this.F.zero),
        this.F.toObject(this.F.one),
        this.F.toObject(this.F.zero)
      ];
    }
    const x = this.F.toObject(a.slice(0, this.F.n8));
    const y = this.F.toObject(a.slice(this.F.n8, this.F.n8 * 2));
    let z;
    if (a.byteLength == this.F.n8 * 3) {
      z = this.F.toObject(a.slice(this.F.n8 * 2, this.F.n8 * 3));
    } else {
      z = this.F.toObject(this.F.one);
    }
    return [x, y, z];
  }
  fromObject(a) {
    const x = this.F.fromObject(a[0]);
    const y = this.F.fromObject(a[1]);
    let z;
    if (a.length == 3) {
      z = this.F.fromObject(a[2]);
    } else {
      z = this.F.one;
    }
    if (this.F.isZero(z, this.F.one)) {
      return this.zeroAffine;
    } else if (this.F.eq(z, this.F.one)) {
      const buff = new Uint8Array(this.F.n8 * 2);
      buff.set(x);
      buff.set(y, this.F.n8);
      return buff;
    } else {
      const buff = new Uint8Array(this.F.n8 * 3);
      buff.set(x);
      buff.set(y, this.F.n8);
      buff.set(z, this.F.n8 * 2);
      return buff;
    }
  }
  e(a) {
    if (a instanceof Uint8Array) return a;
    return this.fromObject(a);
  }
  x(a) {
    const tmp = this.toAffine(a);
    return tmp.slice(0, this.F.n8);
  }
  y(a) {
    const tmp = this.toAffine(a);
    return tmp.slice(this.F.n8);
  }
};
function thread(self2) {
  const MAXMEM = 32767;
  let instance;
  let memory;
  if (self2) {
    self2.onmessage = function(e2) {
      let data;
      if (e2.data) {
        data = e2.data;
      } else {
        data = e2;
      }
      if (data[0].cmd == "INIT") {
        init(data[0]).then(function() {
          self2.postMessage(data.result);
        });
      } else if (data[0].cmd == "TERMINATE") {
        self2.close();
      } else {
        const res = runTask(data);
        self2.postMessage(res);
      }
    };
  }
  async function init(data) {
    const code = new Uint8Array(data.code);
    const wasmModule = await WebAssembly.compile(code);
    memory = new WebAssembly.Memory({ initial: data.init, maximum: MAXMEM });
    instance = await WebAssembly.instantiate(wasmModule, {
      env: {
        "memory": memory
      }
    });
  }
  function alloc(length) {
    const u322 = new Uint32Array(memory.buffer, 0, 1);
    while (u322[0] & 3) u322[0]++;
    const res = u322[0];
    u322[0] += length;
    if (u322[0] + length > memory.buffer.byteLength) {
      const currentPages = memory.buffer.byteLength / 65536;
      let requiredPages = Math.floor((u322[0] + length) / 65536) + 1;
      if (requiredPages > MAXMEM) requiredPages = MAXMEM;
      memory.grow(requiredPages - currentPages);
    }
    return res;
  }
  function allocBuffer(buffer) {
    const p = alloc(buffer.byteLength);
    setBuffer(p, buffer);
    return p;
  }
  function getBuffer(pointer, length) {
    const u8 = new Uint8Array(memory.buffer);
    return new Uint8Array(u8.buffer, u8.byteOffset + pointer, length);
  }
  function setBuffer(pointer, buffer) {
    const u8 = new Uint8Array(memory.buffer);
    u8.set(new Uint8Array(buffer), pointer);
  }
  function runTask(task) {
    if (task[0].cmd == "INIT") {
      return init(task[0]);
    }
    const ctx = {
      vars: [],
      out: []
    };
    const u32a = new Uint32Array(memory.buffer, 0, 1);
    const oldAlloc = u32a[0];
    for (let i = 0; i < task.length; i++) {
      switch (task[i].cmd) {
        case "ALLOCSET":
          ctx.vars[task[i].var] = allocBuffer(task[i].buff);
          break;
        case "ALLOC":
          ctx.vars[task[i].var] = alloc(task[i].len);
          break;
        case "SET":
          setBuffer(ctx.vars[task[i].var], task[i].buff);
          break;
        case "CALL": {
          const params = [];
          for (let j = 0; j < task[i].params.length; j++) {
            const p = task[i].params[j];
            if (typeof p.var !== "undefined") {
              params.push(ctx.vars[p.var] + (p.offset || 0));
            } else if (typeof p.val != "undefined") {
              params.push(p.val);
            }
          }
          instance.exports[task[i].fnName](...params);
          break;
        }
        case "GET":
          ctx.out[task[i].out] = getBuffer(ctx.vars[task[i].var], task[i].len).slice();
          break;
        default:
          throw new Error("Invalid cmd");
      }
    }
    const u32b = new Uint32Array(memory.buffer, 0, 1);
    u32b[0] = oldAlloc;
    return ctx.out;
  }
  return runTask;
}
var MEM_SIZE = 25;
var Deferred = class {
  constructor() {
    this.promise = new Promise((resolve, reject) => {
      this.reject = reject;
      this.resolve = resolve;
    });
  }
};
function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}
var workerSource;
var threadStr = `(${'function thread(self) {\n    const MAXMEM = 32767;\n    let instance;\n    let memory;\n\n    if (self) {\n        self.onmessage = function(e) {\n            let data;\n            if (e.data) {\n                data = e.data;\n            } else {\n                data = e;\n            }\n\n            if (data[0].cmd == "INIT") {\n                init(data[0]).then(function() {\n                    self.postMessage(data.result);\n                });\n            } else if (data[0].cmd == "TERMINATE") {\n                self.close();\n            } else {\n                const res = runTask(data);\n                self.postMessage(res);\n            }\n        };\n    }\n\n    async function init(data) {\n        const code = new Uint8Array(data.code);\n        const wasmModule = await WebAssembly.compile(code);\n        memory = new WebAssembly.Memory({initial:data.init, maximum: MAXMEM});\n\n        instance = await WebAssembly.instantiate(wasmModule, {\n            env: {\n                "memory": memory\n            }\n        });\n    }\n\n\n\n    function alloc(length) {\n        const u32 = new Uint32Array(memory.buffer, 0, 1);\n        while (u32[0] & 3) u32[0]++;  // Return always aligned pointers\n        const res = u32[0];\n        u32[0] += length;\n        if (u32[0] + length > memory.buffer.byteLength) {\n            const currentPages = memory.buffer.byteLength / 0x10000;\n            let requiredPages = Math.floor((u32[0] + length) / 0x10000)+1;\n            if (requiredPages>MAXMEM) requiredPages=MAXMEM;\n            memory.grow(requiredPages-currentPages);\n        }\n        return res;\n    }\n\n    function allocBuffer(buffer) {\n        const p = alloc(buffer.byteLength);\n        setBuffer(p, buffer);\n        return p;\n    }\n\n    function getBuffer(pointer, length) {\n        const u8 = new Uint8Array(memory.buffer);\n        return new Uint8Array(u8.buffer, u8.byteOffset + pointer, length);\n    }\n\n    function setBuffer(pointer, buffer) {\n        const u8 = new Uint8Array(memory.buffer);\n        u8.set(new Uint8Array(buffer), pointer);\n    }\n\n    function runTask(task) {\n        if (task[0].cmd == "INIT") {\n            return init(task[0]);\n        }\n        const ctx = {\n            vars: [],\n            out: []\n        };\n        const u32a = new Uint32Array(memory.buffer, 0, 1);\n        const oldAlloc = u32a[0];\n        for (let i=0; i<task.length; i++) {\n            switch (task[i].cmd) {\n            case "ALLOCSET":\n                ctx.vars[task[i].var] = allocBuffer(task[i].buff);\n                break;\n            case "ALLOC":\n                ctx.vars[task[i].var] = alloc(task[i].len);\n                break;\n            case "SET":\n                setBuffer(ctx.vars[task[i].var], task[i].buff);\n                break;\n            case "CALL": {\n                const params = [];\n                for (let j=0; j<task[i].params.length; j++) {\n                    const p = task[i].params[j];\n                    if (typeof p.var !== "undefined") {\n                        params.push(ctx.vars[p.var] + (p.offset || 0));\n                    } else if (typeof p.val != "undefined") {\n                        params.push(p.val);\n                    }\n                }\n                instance.exports[task[i].fnName](...params);\n                break;\n            }\n            case "GET":\n                ctx.out[task[i].out] = getBuffer(ctx.vars[task[i].var], task[i].len).slice();\n                break;\n            default:\n                throw new Error("Invalid cmd");\n            }\n        }\n        const u32b = new Uint32Array(memory.buffer, 0, 1);\n        u32b[0] = oldAlloc;\n        return ctx.out;\n    }\n\n\n    return runTask;\n}'})(self)`;
{
  if (globalThis?.Blob) {
    const threadBytes = new TextEncoder().encode(threadStr);
    const workerBlob = new Blob([threadBytes], { type: "application/javascript" });
    workerSource = URL.createObjectURL(workerBlob);
  } else {
    workerSource = "data:application/javascript;base64," + globalThis.btoa(threadStr);
  }
}
async function buildThreadManager(wasm2, singleThread) {
  const tm = new ThreadManager();
  tm.memory = new WebAssembly.Memory({ initial: MEM_SIZE });
  tm.u8 = new Uint8Array(tm.memory.buffer);
  tm.u32 = new Uint32Array(tm.memory.buffer);
  const wasmModule = await WebAssembly.compile(wasm2.code);
  tm.instance = await WebAssembly.instantiate(wasmModule, {
    env: {
      "memory": tm.memory
    }
  });
  if (!globalThis?.Worker) {
    singleThread = true;
  }
  tm.singleThread = singleThread;
  tm.initalPFree = tm.u32[0];
  tm.pq = wasm2.pq;
  tm.pr = wasm2.pr;
  tm.pG1gen = wasm2.pG1gen;
  tm.pG1zero = wasm2.pG1zero;
  tm.pG2gen = wasm2.pG2gen;
  tm.pG2zero = wasm2.pG2zero;
  tm.pOneT = wasm2.pOneT;
  if (singleThread) {
    tm.code = wasm2.code;
    tm.taskManager = thread();
    await tm.taskManager([{
      cmd: "INIT",
      init: MEM_SIZE,
      code: tm.code.slice()
    }]);
    tm.concurrency = 1;
  } else {
    tm.workers = [];
    tm.pendingDeferreds = [];
    tm.working = [];
    let concurrency = 2;
    {
      if (typeof navigator === "object" && navigator.hardwareConcurrency) {
        concurrency = navigator.hardwareConcurrency;
      }
    }
    if (concurrency == 0) {
      concurrency = 2;
    }
    if (concurrency > 64) concurrency = 64;
    tm.concurrency = concurrency;
    for (let i = 0; i < concurrency; i++) {
      tm.workers[i] = new Worker(workerSource);
      tm.workers[i].addEventListener("message", getOnMsg(i));
      tm.working[i] = false;
    }
    const initPromises = [];
    for (let i = 0; i < tm.workers.length; i++) {
      const copyCode = wasm2.code.slice();
      initPromises.push(tm.postAction(i, [{
        cmd: "INIT",
        init: MEM_SIZE,
        code: copyCode
      }], [copyCode.buffer]));
    }
    await Promise.all(initPromises);
  }
  return tm;
  function getOnMsg(i) {
    return function(e2) {
      let data;
      if (e2 && e2.data) {
        data = e2.data;
      } else {
        data = e2;
      }
      tm.working[i] = false;
      tm.pendingDeferreds[i].resolve(data);
      tm.processWorks();
    };
  }
}
var ThreadManager = class {
  constructor() {
    this.actionQueue = [];
    this.oldPFree = 0;
  }
  startSyncOp() {
    if (this.oldPFree != 0) throw new Error("Sync operation in progress");
    this.oldPFree = this.u32[0];
  }
  endSyncOp() {
    if (this.oldPFree == 0) throw new Error("No sync operation in progress");
    this.u32[0] = this.oldPFree;
    this.oldPFree = 0;
  }
  postAction(workerId, e2, transfers, _deferred) {
    if (this.working[workerId]) {
      throw new Error("Posting a job t a working worker");
    }
    this.working[workerId] = true;
    this.pendingDeferreds[workerId] = _deferred ? _deferred : new Deferred();
    this.workers[workerId].postMessage(e2, transfers);
    return this.pendingDeferreds[workerId].promise;
  }
  processWorks() {
    for (let i = 0; i < this.workers.length && this.actionQueue.length > 0; i++) {
      if (this.working[i] == false) {
        const work = this.actionQueue.shift();
        this.postAction(i, work.data, work.transfers, work.deferred);
      }
    }
  }
  queueAction(actionData, transfers) {
    const d = new Deferred();
    if (this.singleThread) {
      const res = this.taskManager(actionData);
      d.resolve(res);
    } else {
      this.actionQueue.push({
        data: actionData,
        transfers,
        deferred: d
      });
      this.processWorks();
    }
    return d.promise;
  }
  resetMemory() {
    this.u32[0] = this.initalPFree;
  }
  allocBuff(buff) {
    const pointer = this.alloc(buff.byteLength);
    this.setBuff(pointer, buff);
    return pointer;
  }
  getBuff(pointer, length) {
    return this.u8.slice(pointer, pointer + length);
  }
  setBuff(pointer, buffer) {
    this.u8.set(new Uint8Array(buffer), pointer);
  }
  alloc(length) {
    while (this.u32[0] & 3) this.u32[0]++;
    const res = this.u32[0];
    this.u32[0] += length;
    return res;
  }
  async terminate() {
    for (let i = 0; i < this.workers.length; i++) {
      this.workers[i].postMessage([{ cmd: "TERMINATE" }]);
    }
    await sleep(200);
  }
};
function buildBatchApplyKey(curve2, groupName) {
  const G = curve2[groupName];
  const Fr = curve2.Fr;
  const tm = curve2.tm;
  curve2[groupName].batchApplyKey = async function(buff, first, inc, inType, outType) {
    inType = inType || "affine";
    outType = outType || "affine";
    let fnName, fnAffine;
    let sGin, sGmid, sGout;
    if (groupName == "G1") {
      if (inType == "jacobian") {
        sGin = G.F.n8 * 3;
        fnName = "g1m_batchApplyKey";
      } else {
        sGin = G.F.n8 * 2;
        fnName = "g1m_batchApplyKeyMixed";
      }
      sGmid = G.F.n8 * 3;
      if (outType == "jacobian") {
        sGout = G.F.n8 * 3;
      } else {
        fnAffine = "g1m_batchToAffine";
        sGout = G.F.n8 * 2;
      }
    } else if (groupName == "G2") {
      if (inType == "jacobian") {
        sGin = G.F.n8 * 3;
        fnName = "g2m_batchApplyKey";
      } else {
        sGin = G.F.n8 * 2;
        fnName = "g2m_batchApplyKeyMixed";
      }
      sGmid = G.F.n8 * 3;
      if (outType == "jacobian") {
        sGout = G.F.n8 * 3;
      } else {
        fnAffine = "g2m_batchToAffine";
        sGout = G.F.n8 * 2;
      }
    } else if (groupName == "Fr") {
      fnName = "frm_batchApplyKey";
      sGin = G.n8;
      sGmid = G.n8;
      sGout = G.n8;
    } else {
      throw new Error("Invalid group: " + groupName);
    }
    const nPoints = Math.floor(buff.byteLength / sGin);
    const pointsPerChunk = Math.floor(nPoints / tm.concurrency);
    const opPromises = [];
    inc = Fr.e(inc);
    let t = Fr.e(first);
    for (let i = 0; i < tm.concurrency; i++) {
      let n;
      if (i < tm.concurrency - 1) {
        n = pointsPerChunk;
      } else {
        n = nPoints - i * pointsPerChunk;
      }
      if (n == 0) continue;
      const task = [];
      task.push({
        cmd: "ALLOCSET",
        var: 0,
        buff: buff.slice(i * pointsPerChunk * sGin, i * pointsPerChunk * sGin + n * sGin)
      });
      task.push({ cmd: "ALLOCSET", var: 1, buff: t });
      task.push({ cmd: "ALLOCSET", var: 2, buff: inc });
      task.push({ cmd: "ALLOC", var: 3, len: n * Math.max(sGmid, sGout) });
      task.push({
        cmd: "CALL",
        fnName,
        params: [
          { var: 0 },
          { val: n },
          { var: 1 },
          { var: 2 },
          { var: 3 }
        ]
      });
      if (fnAffine) {
        task.push({
          cmd: "CALL",
          fnName: fnAffine,
          params: [
            { var: 3 },
            { val: n },
            { var: 3 }
          ]
        });
      }
      task.push({ cmd: "GET", out: 0, var: 3, len: n * sGout });
      opPromises.push(tm.queueAction(task));
      t = Fr.mul(t, Fr.exp(inc, n));
    }
    const result = await Promise.all(opPromises);
    let outBuff;
    if (buff instanceof BigBuffer) {
      outBuff = new BigBuffer(nPoints * sGout);
    } else {
      outBuff = new Uint8Array(nPoints * sGout);
    }
    let p = 0;
    for (let i = 0; i < result.length; i++) {
      outBuff.set(result[i][0], p);
      p += result[i][0].byteLength;
    }
    return outBuff;
  };
}
function buildPairing(curve2) {
  const tm = curve2.tm;
  curve2.pairing = function pairing(a, b) {
    tm.startSyncOp();
    const pA = tm.allocBuff(curve2.G1.toJacobian(a));
    const pB = tm.allocBuff(curve2.G2.toJacobian(b));
    const pRes = tm.alloc(curve2.Gt.n8);
    tm.instance.exports[curve2.name + "_pairing"](pA, pB, pRes);
    const res = tm.getBuff(pRes, curve2.Gt.n8);
    tm.endSyncOp();
    return res;
  };
  curve2.pairingEq = async function pairingEq() {
    let buffCt;
    let nEqs;
    if (arguments.length % 2 == 1) {
      buffCt = arguments[arguments.length - 1];
      nEqs = (arguments.length - 1) / 2;
    } else {
      buffCt = curve2.Gt.one;
      nEqs = arguments.length / 2;
    }
    const opPromises = [];
    for (let i = 0; i < nEqs; i++) {
      const task = [];
      const g1Buff = curve2.G1.toJacobian(arguments[i * 2]);
      task.push({ cmd: "ALLOCSET", var: 0, buff: g1Buff });
      task.push({ cmd: "ALLOC", var: 1, len: curve2.prePSize });
      const g2Buff = curve2.G2.toJacobian(arguments[i * 2 + 1]);
      task.push({ cmd: "ALLOCSET", var: 2, buff: g2Buff });
      task.push({ cmd: "ALLOC", var: 3, len: curve2.preQSize });
      task.push({ cmd: "ALLOC", var: 4, len: curve2.Gt.n8 });
      task.push({ cmd: "CALL", fnName: curve2.name + "_prepareG1", params: [
        { var: 0 },
        { var: 1 }
      ] });
      task.push({ cmd: "CALL", fnName: curve2.name + "_prepareG2", params: [
        { var: 2 },
        { var: 3 }
      ] });
      task.push({ cmd: "CALL", fnName: curve2.name + "_millerLoop", params: [
        { var: 1 },
        { var: 3 },
        { var: 4 }
      ] });
      task.push({ cmd: "GET", out: 0, var: 4, len: curve2.Gt.n8 });
      opPromises.push(
        tm.queueAction(task)
      );
    }
    const result = await Promise.all(opPromises);
    tm.startSyncOp();
    const pRes = tm.alloc(curve2.Gt.n8);
    tm.instance.exports.ftm_one(pRes);
    for (let i = 0; i < result.length; i++) {
      const pMR = tm.allocBuff(result[i][0]);
      tm.instance.exports.ftm_mul(pRes, pMR, pRes);
    }
    tm.instance.exports[curve2.name + "_finalExponentiation"](pRes, pRes);
    const pCt = tm.allocBuff(buffCt);
    const r = !!tm.instance.exports.ftm_eq(pRes, pCt);
    tm.endSyncOp();
    return r;
  };
  curve2.prepareG1 = function(p) {
    this.tm.startSyncOp();
    const pP = this.tm.allocBuff(p);
    const pPrepP = this.tm.alloc(this.prePSize);
    this.tm.instance.exports[this.name + "_prepareG1"](pP, pPrepP);
    const res = this.tm.getBuff(pPrepP, this.prePSize);
    this.tm.endSyncOp();
    return res;
  };
  curve2.prepareG2 = function(q) {
    this.tm.startSyncOp();
    const pQ = this.tm.allocBuff(q);
    const pPrepQ = this.tm.alloc(this.preQSize);
    this.tm.instance.exports[this.name + "_prepareG2"](pQ, pPrepQ);
    const res = this.tm.getBuff(pPrepQ, this.preQSize);
    this.tm.endSyncOp();
    return res;
  };
  curve2.millerLoop = function(preP, preQ) {
    this.tm.startSyncOp();
    const pPreP = this.tm.allocBuff(preP);
    const pPreQ = this.tm.allocBuff(preQ);
    const pRes = this.tm.alloc(this.Gt.n8);
    this.tm.instance.exports[this.name + "_millerLoop"](pPreP, pPreQ, pRes);
    const res = this.tm.getBuff(pRes, this.Gt.n8);
    this.tm.endSyncOp();
    return res;
  };
  curve2.finalExponentiation = function(a) {
    this.tm.startSyncOp();
    const pA = this.tm.allocBuff(a);
    const pRes = this.tm.alloc(this.Gt.n8);
    this.tm.instance.exports[this.name + "_finalExponentiation"](pA, pRes);
    const res = this.tm.getBuff(pRes, this.Gt.n8);
    this.tm.endSyncOp();
    return res;
  };
}
var pTSizes = [
  1,
  1,
  1,
  1,
  2,
  3,
  4,
  5,
  6,
  7,
  7,
  8,
  9,
  10,
  11,
  12,
  13,
  13,
  14,
  15,
  16,
  16,
  17,
  17,
  17,
  17,
  17,
  17,
  17,
  17,
  17,
  17
];
function buildMultiexp2(curve2, groupName) {
  const G = curve2[groupName];
  const tm = G.tm;
  async function _multiExpChunk(buffBases, buffScalars, inType, logger, logText) {
    if (!(buffBases instanceof Uint8Array)) {
      if (logger) logger.error(`${logText} _multiExpChunk buffBases is not Uint8Array`);
      throw new Error(`${logText} _multiExpChunk buffBases is not Uint8Array`);
    }
    if (!(buffScalars instanceof Uint8Array)) {
      if (logger) logger.error(`${logText} _multiExpChunk buffScalars is not Uint8Array`);
      throw new Error(`${logText} _multiExpChunk buffScalars is not Uint8Array`);
    }
    inType = inType || "affine";
    let sGIn;
    let fnName;
    if (groupName == "G1") {
      if (inType == "affine") {
        fnName = "g1m_multiexpAffine_chunk";
        sGIn = G.F.n8 * 2;
      } else {
        fnName = "g1m_multiexp_chunk";
        sGIn = G.F.n8 * 3;
      }
    } else if (groupName == "G2") {
      if (inType == "affine") {
        fnName = "g2m_multiexpAffine_chunk";
        sGIn = G.F.n8 * 2;
      } else {
        fnName = "g2m_multiexp_chunk";
        sGIn = G.F.n8 * 3;
      }
    } else {
      throw new Error("Invalid group");
    }
    const nPoints = Math.floor(buffBases.byteLength / sGIn);
    if (nPoints == 0) return G.zero;
    const sScalar = Math.floor(buffScalars.byteLength / nPoints);
    if (sScalar * nPoints != buffScalars.byteLength) {
      throw new Error("Scalar size does not match");
    }
    const bitChunkSize = pTSizes[log2(nPoints)];
    const nChunks = Math.floor((sScalar * 8 - 1) / bitChunkSize) + 1;
    const opPromises = [];
    for (let i = 0; i < nChunks; i++) {
      const task = [
        { cmd: "ALLOCSET", var: 0, buff: buffBases },
        { cmd: "ALLOCSET", var: 1, buff: buffScalars },
        { cmd: "ALLOC", var: 2, len: G.F.n8 * 3 },
        { cmd: "CALL", fnName, params: [
          { var: 0 },
          { var: 1 },
          { val: sScalar },
          { val: nPoints },
          { val: i * bitChunkSize },
          { val: Math.min(sScalar * 8 - i * bitChunkSize, bitChunkSize) },
          { var: 2 }
        ] },
        { cmd: "GET", out: 0, var: 2, len: G.F.n8 * 3 }
      ];
      opPromises.push(
        G.tm.queueAction(task)
      );
    }
    const result = await Promise.all(opPromises);
    let res = G.zero;
    for (let i = result.length - 1; i >= 0; i--) {
      if (!G.isZero(res)) {
        for (let j = 0; j < bitChunkSize; j++) res = G.double(res);
      }
      res = G.add(res, result[i][0]);
    }
    return res;
  }
  async function _multiExp(buffBases, buffScalars, inType, logger, logText) {
    const MAX_CHUNK_SIZE = 1 << 22;
    const MIN_CHUNK_SIZE = 1 << 10;
    let sGIn;
    if (groupName == "G1") {
      if (inType == "affine") {
        sGIn = G.F.n8 * 2;
      } else {
        sGIn = G.F.n8 * 3;
      }
    } else if (groupName == "G2") {
      if (inType == "affine") {
        sGIn = G.F.n8 * 2;
      } else {
        sGIn = G.F.n8 * 3;
      }
    } else {
      throw new Error("Invalid group");
    }
    const nPoints = Math.floor(buffBases.byteLength / sGIn);
    const sScalar = Math.floor(buffScalars.byteLength / nPoints);
    if (sScalar * nPoints != buffScalars.byteLength) {
      throw new Error("Scalar size does not match");
    }
    const bitChunkSize = pTSizes[log2(nPoints)];
    const nChunks = Math.floor((sScalar * 8 - 1) / bitChunkSize) + 1;
    let chunkSize;
    chunkSize = Math.floor(nPoints / (tm.concurrency / nChunks));
    if (chunkSize > MAX_CHUNK_SIZE) chunkSize = MAX_CHUNK_SIZE;
    if (chunkSize < MIN_CHUNK_SIZE) chunkSize = MIN_CHUNK_SIZE;
    const opPromises = [];
    for (let i = 0; i < nPoints; i += chunkSize) {
      if (logger) logger.debug(`Multiexp start: ${logText}: ${i}/${nPoints}`);
      const n = Math.min(nPoints - i, chunkSize);
      const buffBasesChunk = buffBases.slice(i * sGIn, (i + n) * sGIn);
      const buffScalarsChunk = buffScalars.slice(i * sScalar, (i + n) * sScalar);
      opPromises.push(_multiExpChunk(buffBasesChunk, buffScalarsChunk, inType, logger, logText).then((r) => {
        if (logger) logger.debug(`Multiexp end: ${logText}: ${i}/${nPoints}`);
        return r;
      }));
    }
    const result = await Promise.all(opPromises);
    let res = G.zero;
    for (let i = result.length - 1; i >= 0; i--) {
      res = G.add(res, result[i]);
    }
    return res;
  }
  G.multiExp = async function multiExpAffine(buffBases, buffScalars, logger, logText) {
    return await _multiExp(buffBases, buffScalars, "jacobian", logger, logText);
  };
  G.multiExpAffine = async function multiExpAffine(buffBases, buffScalars, logger, logText) {
    return await _multiExp(buffBases, buffScalars, "affine", logger, logText);
  };
}
function buildFFT2(curve2, groupName) {
  const G = curve2[groupName];
  const Fr = curve2.Fr;
  const tm = G.tm;
  async function _fft(buff, inverse, inType, outType, logger, loggerTxt) {
    inType = inType || "affine";
    outType = outType || "affine";
    const MAX_BITS_THREAD = 14;
    let sIn, sMid, sOut, fnIn2Mid, fnMid2Out, fnFFTMix, fnFFTJoin, fnFFTFinal;
    if (groupName == "G1") {
      if (inType == "affine") {
        sIn = G.F.n8 * 2;
        fnIn2Mid = "g1m_batchToJacobian";
      } else {
        sIn = G.F.n8 * 3;
      }
      sMid = G.F.n8 * 3;
      if (inverse) {
        fnFFTFinal = "g1m_fftFinal";
      }
      fnFFTJoin = "g1m_fftJoin";
      fnFFTMix = "g1m_fftMix";
      if (outType == "affine") {
        sOut = G.F.n8 * 2;
        fnMid2Out = "g1m_batchToAffine";
      } else {
        sOut = G.F.n8 * 3;
      }
    } else if (groupName == "G2") {
      if (inType == "affine") {
        sIn = G.F.n8 * 2;
        fnIn2Mid = "g2m_batchToJacobian";
      } else {
        sIn = G.F.n8 * 3;
      }
      sMid = G.F.n8 * 3;
      if (inverse) {
        fnFFTFinal = "g2m_fftFinal";
      }
      fnFFTJoin = "g2m_fftJoin";
      fnFFTMix = "g2m_fftMix";
      if (outType == "affine") {
        sOut = G.F.n8 * 2;
        fnMid2Out = "g2m_batchToAffine";
      } else {
        sOut = G.F.n8 * 3;
      }
    } else if (groupName == "Fr") {
      sIn = G.n8;
      sMid = G.n8;
      sOut = G.n8;
      if (inverse) {
        fnFFTFinal = "frm_fftFinal";
      }
      fnFFTMix = "frm_fftMix";
      fnFFTJoin = "frm_fftJoin";
    }
    let returnArray = false;
    if (Array.isArray(buff)) {
      buff = array2buffer(buff, sIn);
      returnArray = true;
    } else {
      buff = buff.slice(0, buff.byteLength);
    }
    const nPoints = buff.byteLength / sIn;
    const bits2 = log2(nPoints);
    if (1 << bits2 != nPoints) {
      throw new Error("fft must be multiple of 2");
    }
    if (bits2 == Fr.s + 1) {
      let buffOut2;
      if (inverse) {
        buffOut2 = await _fftExtInv(buff, inType, outType, logger, loggerTxt);
      } else {
        buffOut2 = await _fftExt(buff, inType, outType, logger, loggerTxt);
      }
      if (returnArray) {
        return buffer2array(buffOut2, sOut);
      } else {
        return buffOut2;
      }
    }
    let inv;
    if (inverse) {
      inv = Fr.inv(Fr.e(nPoints));
    }
    let buffOut;
    buffReverseBits(buff, sIn);
    let chunks;
    let pointsInChunk = Math.min(1 << MAX_BITS_THREAD, nPoints);
    let nChunks = nPoints / pointsInChunk;
    while (nChunks < tm.concurrency && pointsInChunk >= 16) {
      nChunks *= 2;
      pointsInChunk /= 2;
    }
    const l2Chunk = log2(pointsInChunk);
    const promises = [];
    for (let i = 0; i < nChunks; i++) {
      if (logger) logger.debug(`${loggerTxt}: fft ${bits2} mix start: ${i}/${nChunks}`);
      const task = [];
      task.push({ cmd: "ALLOC", var: 0, len: sMid * pointsInChunk });
      const buffChunk = buff.slice(pointsInChunk * i * sIn, pointsInChunk * (i + 1) * sIn);
      task.push({ cmd: "SET", var: 0, buff: buffChunk });
      if (fnIn2Mid) {
        task.push({ cmd: "CALL", fnName: fnIn2Mid, params: [{ var: 0 }, { val: pointsInChunk }, { var: 0 }] });
      }
      for (let j = 1; j <= l2Chunk; j++) {
        task.push({ cmd: "CALL", fnName: fnFFTMix, params: [{ var: 0 }, { val: pointsInChunk }, { val: j }] });
      }
      if (l2Chunk == bits2) {
        if (fnFFTFinal) {
          task.push({ cmd: "ALLOCSET", var: 1, buff: inv });
          task.push({ cmd: "CALL", fnName: fnFFTFinal, params: [
            { var: 0 },
            { val: pointsInChunk },
            { var: 1 }
          ] });
        }
        if (fnMid2Out) {
          task.push({ cmd: "CALL", fnName: fnMid2Out, params: [{ var: 0 }, { val: pointsInChunk }, { var: 0 }] });
        }
        task.push({ cmd: "GET", out: 0, var: 0, len: pointsInChunk * sOut });
      } else {
        task.push({ cmd: "GET", out: 0, var: 0, len: sMid * pointsInChunk });
      }
      promises.push(tm.queueAction(task).then((r) => {
        if (logger) logger.debug(`${loggerTxt}: fft ${bits2} mix end: ${i}/${nChunks}`);
        return r;
      }));
    }
    chunks = await Promise.all(promises);
    for (let i = 0; i < nChunks; i++) chunks[i] = chunks[i][0];
    for (let i = l2Chunk + 1; i <= bits2; i++) {
      if (logger) logger.debug(`${loggerTxt}: fft  ${bits2}  join: ${i}/${bits2}`);
      const nGroups = 1 << bits2 - i;
      const nChunksPerGroup = nChunks / nGroups;
      const opPromises = [];
      for (let j = 0; j < nGroups; j++) {
        for (let k = 0; k < nChunksPerGroup / 2; k++) {
          const first = Fr.exp(Fr.w[i], k * pointsInChunk);
          const inc = Fr.w[i];
          const o1 = j * nChunksPerGroup + k;
          const o2 = j * nChunksPerGroup + k + nChunksPerGroup / 2;
          const task = [];
          task.push({ cmd: "ALLOCSET", var: 0, buff: chunks[o1] });
          task.push({ cmd: "ALLOCSET", var: 1, buff: chunks[o2] });
          task.push({ cmd: "ALLOCSET", var: 2, buff: first });
          task.push({ cmd: "ALLOCSET", var: 3, buff: inc });
          task.push({ cmd: "CALL", fnName: fnFFTJoin, params: [
            { var: 0 },
            { var: 1 },
            { val: pointsInChunk },
            { var: 2 },
            { var: 3 }
          ] });
          if (i == bits2) {
            if (fnFFTFinal) {
              task.push({ cmd: "ALLOCSET", var: 4, buff: inv });
              task.push({ cmd: "CALL", fnName: fnFFTFinal, params: [
                { var: 0 },
                { val: pointsInChunk },
                { var: 4 }
              ] });
              task.push({ cmd: "CALL", fnName: fnFFTFinal, params: [
                { var: 1 },
                { val: pointsInChunk },
                { var: 4 }
              ] });
            }
            if (fnMid2Out) {
              task.push({ cmd: "CALL", fnName: fnMid2Out, params: [{ var: 0 }, { val: pointsInChunk }, { var: 0 }] });
              task.push({ cmd: "CALL", fnName: fnMid2Out, params: [{ var: 1 }, { val: pointsInChunk }, { var: 1 }] });
            }
            task.push({ cmd: "GET", out: 0, var: 0, len: pointsInChunk * sOut });
            task.push({ cmd: "GET", out: 1, var: 1, len: pointsInChunk * sOut });
          } else {
            task.push({ cmd: "GET", out: 0, var: 0, len: pointsInChunk * sMid });
            task.push({ cmd: "GET", out: 1, var: 1, len: pointsInChunk * sMid });
          }
          opPromises.push(tm.queueAction(task).then((r) => {
            if (logger) logger.debug(`${loggerTxt}: fft ${bits2} join  ${i}/${bits2}  ${j + 1}/${nGroups} ${k}/${nChunksPerGroup / 2}`);
            return r;
          }));
        }
      }
      const res = await Promise.all(opPromises);
      for (let j = 0; j < nGroups; j++) {
        for (let k = 0; k < nChunksPerGroup / 2; k++) {
          const o1 = j * nChunksPerGroup + k;
          const o2 = j * nChunksPerGroup + k + nChunksPerGroup / 2;
          const resChunk = res.shift();
          chunks[o1] = resChunk[0];
          chunks[o2] = resChunk[1];
        }
      }
    }
    if (buff instanceof BigBuffer) {
      buffOut = new BigBuffer(nPoints * sOut);
    } else {
      buffOut = new Uint8Array(nPoints * sOut);
    }
    if (inverse) {
      buffOut.set(chunks[0].slice((pointsInChunk - 1) * sOut));
      let p = sOut;
      for (let i = nChunks - 1; i > 0; i--) {
        buffOut.set(chunks[i], p);
        p += pointsInChunk * sOut;
        delete chunks[i];
      }
      buffOut.set(chunks[0].slice(0, (pointsInChunk - 1) * sOut), p);
      delete chunks[0];
    } else {
      for (let i = 0; i < nChunks; i++) {
        buffOut.set(chunks[i], pointsInChunk * sOut * i);
        delete chunks[i];
      }
    }
    if (returnArray) {
      return buffer2array(buffOut, sOut);
    } else {
      return buffOut;
    }
  }
  async function _fftExt(buff, inType, outType, logger, loggerTxt) {
    let b1, b2;
    b1 = buff.slice(0, buff.byteLength / 2);
    b2 = buff.slice(buff.byteLength / 2, buff.byteLength);
    const promises = [];
    [b1, b2] = await _fftJoinExt(b1, b2, "fftJoinExt", Fr.one, Fr.shift, inType, "jacobian", logger, loggerTxt);
    promises.push(_fft(b1, false, "jacobian", outType, logger, loggerTxt));
    promises.push(_fft(b2, false, "jacobian", outType, logger, loggerTxt));
    const res1 = await Promise.all(promises);
    let buffOut;
    if (res1[0].byteLength > 1 << 28) {
      buffOut = new BigBuffer(res1[0].byteLength * 2);
    } else {
      buffOut = new Uint8Array(res1[0].byteLength * 2);
    }
    buffOut.set(res1[0]);
    buffOut.set(res1[1], res1[0].byteLength);
    return buffOut;
  }
  async function _fftExtInv(buff, inType, outType, logger, loggerTxt) {
    let b1, b2;
    b1 = buff.slice(0, buff.byteLength / 2);
    b2 = buff.slice(buff.byteLength / 2, buff.byteLength);
    const promises = [];
    promises.push(_fft(b1, true, inType, "jacobian", logger, loggerTxt));
    promises.push(_fft(b2, true, inType, "jacobian", logger, loggerTxt));
    [b1, b2] = await Promise.all(promises);
    const res1 = await _fftJoinExt(b1, b2, "fftJoinExtInv", Fr.one, Fr.shiftInv, "jacobian", outType, logger, loggerTxt);
    let buffOut;
    if (res1[0].byteLength > 1 << 28) {
      buffOut = new BigBuffer(res1[0].byteLength * 2);
    } else {
      buffOut = new Uint8Array(res1[0].byteLength * 2);
    }
    buffOut.set(res1[0]);
    buffOut.set(res1[1], res1[0].byteLength);
    return buffOut;
  }
  async function _fftJoinExt(buff1, buff2, fn, first, inc, inType, outType, logger, loggerTxt) {
    const MAX_CHUNK_SIZE = 1 << 16;
    const MIN_CHUNK_SIZE = 1 << 4;
    let fnName;
    let fnIn2Mid, fnMid2Out;
    let sOut, sIn, sMid;
    if (groupName == "G1") {
      if (inType == "affine") {
        sIn = G.F.n8 * 2;
        fnIn2Mid = "g1m_batchToJacobian";
      } else {
        sIn = G.F.n8 * 3;
      }
      sMid = G.F.n8 * 3;
      fnName = "g1m_" + fn;
      if (outType == "affine") {
        fnMid2Out = "g1m_batchToAffine";
        sOut = G.F.n8 * 2;
      } else {
        sOut = G.F.n8 * 3;
      }
    } else if (groupName == "G2") {
      if (inType == "affine") {
        sIn = G.F.n8 * 2;
        fnIn2Mid = "g2m_batchToJacobian";
      } else {
        sIn = G.F.n8 * 3;
      }
      fnName = "g2m_" + fn;
      sMid = G.F.n8 * 3;
      if (outType == "affine") {
        fnMid2Out = "g2m_batchToAffine";
        sOut = G.F.n8 * 2;
      } else {
        sOut = G.F.n8 * 3;
      }
    } else if (groupName == "Fr") {
      sIn = Fr.n8;
      sOut = Fr.n8;
      sMid = Fr.n8;
      fnName = "frm_" + fn;
    } else {
      throw new Error("Invalid group");
    }
    if (buff1.byteLength != buff2.byteLength) {
      throw new Error("Invalid buffer size");
    }
    const nPoints = Math.floor(buff1.byteLength / sIn);
    if (nPoints != 1 << log2(nPoints)) {
      throw new Error("Invalid number of points");
    }
    let chunkSize = Math.floor(nPoints / tm.concurrency);
    if (chunkSize < MIN_CHUNK_SIZE) chunkSize = MIN_CHUNK_SIZE;
    if (chunkSize > MAX_CHUNK_SIZE) chunkSize = MAX_CHUNK_SIZE;
    const opPromises = [];
    for (let i = 0; i < nPoints; i += chunkSize) {
      if (logger) logger.debug(`${loggerTxt}: fftJoinExt Start: ${i}/${nPoints}`);
      const n = Math.min(nPoints - i, chunkSize);
      const firstChunk = Fr.mul(first, Fr.exp(inc, i));
      const task = [];
      const b1 = buff1.slice(i * sIn, (i + n) * sIn);
      const b2 = buff2.slice(i * sIn, (i + n) * sIn);
      task.push({ cmd: "ALLOC", var: 0, len: sMid * n });
      task.push({ cmd: "SET", var: 0, buff: b1 });
      task.push({ cmd: "ALLOC", var: 1, len: sMid * n });
      task.push({ cmd: "SET", var: 1, buff: b2 });
      task.push({ cmd: "ALLOCSET", var: 2, buff: firstChunk });
      task.push({ cmd: "ALLOCSET", var: 3, buff: inc });
      if (fnIn2Mid) {
        task.push({ cmd: "CALL", fnName: fnIn2Mid, params: [{ var: 0 }, { val: n }, { var: 0 }] });
        task.push({ cmd: "CALL", fnName: fnIn2Mid, params: [{ var: 1 }, { val: n }, { var: 1 }] });
      }
      task.push({ cmd: "CALL", fnName, params: [
        { var: 0 },
        { var: 1 },
        { val: n },
        { var: 2 },
        { var: 3 },
        { val: Fr.s }
      ] });
      if (fnMid2Out) {
        task.push({ cmd: "CALL", fnName: fnMid2Out, params: [{ var: 0 }, { val: n }, { var: 0 }] });
        task.push({ cmd: "CALL", fnName: fnMid2Out, params: [{ var: 1 }, { val: n }, { var: 1 }] });
      }
      task.push({ cmd: "GET", out: 0, var: 0, len: n * sOut });
      task.push({ cmd: "GET", out: 1, var: 1, len: n * sOut });
      opPromises.push(
        tm.queueAction(task).then((r) => {
          if (logger) logger.debug(`${loggerTxt}: fftJoinExt End: ${i}/${nPoints}`);
          return r;
        })
      );
    }
    const result = await Promise.all(opPromises);
    let fullBuffOut1;
    let fullBuffOut2;
    if (nPoints * sOut > 1 << 28) {
      fullBuffOut1 = new BigBuffer(nPoints * sOut);
      fullBuffOut2 = new BigBuffer(nPoints * sOut);
    } else {
      fullBuffOut1 = new Uint8Array(nPoints * sOut);
      fullBuffOut2 = new Uint8Array(nPoints * sOut);
    }
    let p = 0;
    for (let i = 0; i < result.length; i++) {
      fullBuffOut1.set(result[i][0], p);
      fullBuffOut2.set(result[i][1], p);
      p += result[i][0].byteLength;
    }
    return [fullBuffOut1, fullBuffOut2];
  }
  G.fft = async function(buff, inType, outType, logger, loggerTxt) {
    return await _fft(buff, false, inType, outType, logger, loggerTxt);
  };
  G.ifft = async function(buff, inType, outType, logger, loggerTxt) {
    return await _fft(buff, true, inType, outType, logger, loggerTxt);
  };
  G.lagrangeEvaluations = async function(buff, inType, outType, logger, loggerTxt) {
    inType = inType || "affine";
    outType = outType || "affine";
    let sIn;
    if (groupName == "G1") {
      if (inType == "affine") {
        sIn = G.F.n8 * 2;
      } else {
        sIn = G.F.n8 * 3;
      }
    } else if (groupName == "G2") {
      if (inType == "affine") {
        sIn = G.F.n8 * 2;
      } else {
        sIn = G.F.n8 * 3;
      }
    } else if (groupName == "Fr") {
      sIn = Fr.n8;
    } else {
      throw new Error("Invalid group");
    }
    const nPoints = buff.byteLength / sIn;
    const bits2 = log2(nPoints);
    if (2 ** bits2 * sIn != buff.byteLength) {
      if (logger) logger.error("lagrangeEvaluations iinvalid input size");
      throw new Error("lagrangeEvaluations invalid Input size");
    }
    if (bits2 <= Fr.s) {
      return await G.ifft(buff, inType, outType, logger, loggerTxt);
    }
    if (bits2 > Fr.s + 1) {
      if (logger) logger.error("lagrangeEvaluations input too big");
      throw new Error("lagrangeEvaluations input too big");
    }
    let t0 = buff.slice(0, buff.byteLength / 2);
    let t1 = buff.slice(buff.byteLength / 2, buff.byteLength);
    const shiftToSmallM = Fr.exp(Fr.shift, nPoints / 2);
    const sConst = Fr.inv(Fr.sub(Fr.one, shiftToSmallM));
    [t0, t1] = await _fftJoinExt(t0, t1, "prepareLagrangeEvaluation", sConst, Fr.shiftInv, inType, "jacobian", logger, loggerTxt + " prep");
    const promises = [];
    promises.push(_fft(t0, true, "jacobian", outType, logger, loggerTxt + " t0"));
    promises.push(_fft(t1, true, "jacobian", outType, logger, loggerTxt + " t1"));
    [t0, t1] = await Promise.all(promises);
    let buffOut;
    if (t0.byteLength > 1 << 28) {
      buffOut = new BigBuffer(t0.byteLength * 2);
    } else {
      buffOut = new Uint8Array(t0.byteLength * 2);
    }
    buffOut.set(t0);
    buffOut.set(t1, t0.byteLength);
    return buffOut;
  };
  G.fftMix = async function fftMix(buff) {
    const sG = G.F.n8 * 3;
    let fnName, fnFFTJoin;
    if (groupName == "G1") {
      fnName = "g1m_fftMix";
      fnFFTJoin = "g1m_fftJoin";
    } else if (groupName == "G2") {
      fnName = "g2m_fftMix";
      fnFFTJoin = "g2m_fftJoin";
    } else if (groupName == "Fr") {
      fnName = "frm_fftMix";
      fnFFTJoin = "frm_fftJoin";
    } else {
      throw new Error("Invalid group");
    }
    const nPoints = Math.floor(buff.byteLength / sG);
    const power = log2(nPoints);
    let nChunks = 1 << log2(tm.concurrency);
    if (nPoints <= nChunks * 2) nChunks = 1;
    const pointsPerChunk = nPoints / nChunks;
    const powerChunk = log2(pointsPerChunk);
    const opPromises = [];
    for (let i = 0; i < nChunks; i++) {
      const task = [];
      const b = buff.slice(i * pointsPerChunk * sG, (i + 1) * pointsPerChunk * sG);
      task.push({ cmd: "ALLOCSET", var: 0, buff: b });
      for (let j = 1; j <= powerChunk; j++) {
        task.push({ cmd: "CALL", fnName, params: [
          { var: 0 },
          { val: pointsPerChunk },
          { val: j }
        ] });
      }
      task.push({ cmd: "GET", out: 0, var: 0, len: pointsPerChunk * sG });
      opPromises.push(
        tm.queueAction(task)
      );
    }
    const result = await Promise.all(opPromises);
    const chunks = [];
    for (let i = 0; i < result.length; i++) chunks[i] = result[i][0];
    for (let i = powerChunk + 1; i <= power; i++) {
      const nGroups = 1 << power - i;
      const nChunksPerGroup = nChunks / nGroups;
      const opPromises2 = [];
      for (let j = 0; j < nGroups; j++) {
        for (let k = 0; k < nChunksPerGroup / 2; k++) {
          const first = Fr.exp(Fr.w[i], k * pointsPerChunk);
          const inc = Fr.w[i];
          const o1 = j * nChunksPerGroup + k;
          const o2 = j * nChunksPerGroup + k + nChunksPerGroup / 2;
          const task = [];
          task.push({ cmd: "ALLOCSET", var: 0, buff: chunks[o1] });
          task.push({ cmd: "ALLOCSET", var: 1, buff: chunks[o2] });
          task.push({ cmd: "ALLOCSET", var: 2, buff: first });
          task.push({ cmd: "ALLOCSET", var: 3, buff: inc });
          task.push({ cmd: "CALL", fnName: fnFFTJoin, params: [
            { var: 0 },
            { var: 1 },
            { val: pointsPerChunk },
            { var: 2 },
            { var: 3 }
          ] });
          task.push({ cmd: "GET", out: 0, var: 0, len: pointsPerChunk * sG });
          task.push({ cmd: "GET", out: 1, var: 1, len: pointsPerChunk * sG });
          opPromises2.push(tm.queueAction(task));
        }
      }
      const res = await Promise.all(opPromises2);
      for (let j = 0; j < nGroups; j++) {
        for (let k = 0; k < nChunksPerGroup / 2; k++) {
          const o1 = j * nChunksPerGroup + k;
          const o2 = j * nChunksPerGroup + k + nChunksPerGroup / 2;
          const resChunk = res.shift();
          chunks[o1] = resChunk[0];
          chunks[o2] = resChunk[1];
        }
      }
    }
    let fullBuffOut;
    if (buff instanceof BigBuffer) {
      fullBuffOut = new BigBuffer(nPoints * sG);
    } else {
      fullBuffOut = new Uint8Array(nPoints * sG);
    }
    let p = 0;
    for (let i = 0; i < nChunks; i++) {
      fullBuffOut.set(chunks[i], p);
      p += chunks[i].byteLength;
    }
    return fullBuffOut;
  };
  G.fftJoin = async function fftJoin(buff1, buff2, first, inc) {
    const sG = G.F.n8 * 3;
    let fnName;
    if (groupName == "G1") {
      fnName = "g1m_fftJoin";
    } else if (groupName == "G2") {
      fnName = "g2m_fftJoin";
    } else if (groupName == "Fr") {
      fnName = "frm_fftJoin";
    } else {
      throw new Error("Invalid group");
    }
    if (buff1.byteLength != buff2.byteLength) {
      throw new Error("Invalid buffer size");
    }
    const nPoints = Math.floor(buff1.byteLength / sG);
    if (nPoints != 1 << log2(nPoints)) {
      throw new Error("Invalid number of points");
    }
    let nChunks = 1 << log2(tm.concurrency);
    if (nPoints <= nChunks * 2) nChunks = 1;
    const pointsPerChunk = nPoints / nChunks;
    const opPromises = [];
    for (let i = 0; i < nChunks; i++) {
      const task = [];
      const firstChunk = Fr.mul(first, Fr.exp(inc, i * pointsPerChunk));
      const b1 = buff1.slice(i * pointsPerChunk * sG, (i + 1) * pointsPerChunk * sG);
      const b2 = buff2.slice(i * pointsPerChunk * sG, (i + 1) * pointsPerChunk * sG);
      task.push({ cmd: "ALLOCSET", var: 0, buff: b1 });
      task.push({ cmd: "ALLOCSET", var: 1, buff: b2 });
      task.push({ cmd: "ALLOCSET", var: 2, buff: firstChunk });
      task.push({ cmd: "ALLOCSET", var: 3, buff: inc });
      task.push({ cmd: "CALL", fnName, params: [
        { var: 0 },
        { var: 1 },
        { val: pointsPerChunk },
        { var: 2 },
        { var: 3 }
      ] });
      task.push({ cmd: "GET", out: 0, var: 0, len: pointsPerChunk * sG });
      task.push({ cmd: "GET", out: 1, var: 1, len: pointsPerChunk * sG });
      opPromises.push(
        tm.queueAction(task)
      );
    }
    const result = await Promise.all(opPromises);
    let fullBuffOut1;
    let fullBuffOut2;
    if (buff1 instanceof BigBuffer) {
      fullBuffOut1 = new BigBuffer(nPoints * sG);
      fullBuffOut2 = new BigBuffer(nPoints * sG);
    } else {
      fullBuffOut1 = new Uint8Array(nPoints * sG);
      fullBuffOut2 = new Uint8Array(nPoints * sG);
    }
    let p = 0;
    for (let i = 0; i < result.length; i++) {
      fullBuffOut1.set(result[i][0], p);
      fullBuffOut2.set(result[i][1], p);
      p += result[i][0].byteLength;
    }
    return [fullBuffOut1, fullBuffOut2];
  };
  G.fftFinal = async function fftFinal(buff, factor) {
    const sG = G.F.n8 * 3;
    const sGout = G.F.n8 * 2;
    let fnName, fnToAffine;
    if (groupName == "G1") {
      fnName = "g1m_fftFinal";
      fnToAffine = "g1m_batchToAffine";
    } else if (groupName == "G2") {
      fnName = "g2m_fftFinal";
      fnToAffine = "g2m_batchToAffine";
    } else {
      throw new Error("Invalid group");
    }
    const nPoints = Math.floor(buff.byteLength / sG);
    if (nPoints != 1 << log2(nPoints)) {
      throw new Error("Invalid number of points");
    }
    const pointsPerChunk = Math.floor(nPoints / tm.concurrency);
    const opPromises = [];
    for (let i = 0; i < tm.concurrency; i++) {
      let n;
      if (i < tm.concurrency - 1) {
        n = pointsPerChunk;
      } else {
        n = nPoints - i * pointsPerChunk;
      }
      if (n == 0) continue;
      const task = [];
      const b = buff.slice(i * pointsPerChunk * sG, (i * pointsPerChunk + n) * sG);
      task.push({ cmd: "ALLOCSET", var: 0, buff: b });
      task.push({ cmd: "ALLOCSET", var: 1, buff: factor });
      task.push({ cmd: "CALL", fnName, params: [
        { var: 0 },
        { val: n },
        { var: 1 }
      ] });
      task.push({ cmd: "CALL", fnName: fnToAffine, params: [
        { var: 0 },
        { val: n },
        { var: 0 }
      ] });
      task.push({ cmd: "GET", out: 0, var: 0, len: n * sGout });
      opPromises.push(
        tm.queueAction(task)
      );
    }
    const result = await Promise.all(opPromises);
    let fullBuffOut;
    if (buff instanceof BigBuffer) {
      fullBuffOut = new BigBuffer(nPoints * sGout);
    } else {
      fullBuffOut = new Uint8Array(nPoints * sGout);
    }
    let p = 0;
    for (let i = result.length - 1; i >= 0; i--) {
      fullBuffOut.set(result[i][0], p);
      p += result[i][0].byteLength;
    }
    return fullBuffOut;
  };
}
async function buildEngine(params) {
  const tm = await buildThreadManager(params.wasm, params.singleThread);
  const curve2 = {};
  curve2.q = e(params.wasm.q.toString());
  curve2.r = e(params.wasm.r.toString());
  curve2.name = params.name;
  curve2.tm = tm;
  curve2.prePSize = params.wasm.prePSize;
  curve2.preQSize = params.wasm.preQSize;
  curve2.Fr = new WasmField1(tm, "frm", params.n8r, params.r);
  curve2.F1 = new WasmField1(tm, "f1m", params.n8q, params.q);
  curve2.F2 = new WasmField2(tm, "f2m", curve2.F1);
  curve2.G1 = new WasmCurve(tm, "g1m", curve2.F1, params.wasm.pG1gen, params.wasm.pG1b, params.cofactorG1);
  curve2.G2 = new WasmCurve(tm, "g2m", curve2.F2, params.wasm.pG2gen, params.wasm.pG2b, params.cofactorG2);
  curve2.F6 = new WasmField3(tm, "f6m", curve2.F2);
  curve2.F12 = new WasmField2(tm, "ftm", curve2.F6);
  curve2.Gt = curve2.F12;
  buildBatchApplyKey(curve2, "G1");
  buildBatchApplyKey(curve2, "G2");
  buildBatchApplyKey(curve2, "Fr");
  buildMultiexp2(curve2, "G1");
  buildMultiexp2(curve2, "G2");
  buildFFT2(curve2, "G1");
  buildFFT2(curve2, "G2");
  buildFFT2(curve2, "Fr");
  buildPairing(curve2);
  curve2.array2buffer = function(arr, sG) {
    const buff = new Uint8Array(sG * arr.length);
    for (let i = 0; i < arr.length; i++) {
      buff.set(arr[i], i * sG);
    }
    return buff;
  };
  curve2.buffer2array = function(buff, sG) {
    const n = buff.byteLength / sG;
    const arr = new Array(n);
    for (let i = 0; i < n; i++) {
      arr[i] = buff.slice(i * sG, i * sG + sG);
    }
    return arr;
  };
  return curve2;
}
function toNumber(n) {
  return BigInt(n);
}
function isNegative(n) {
  return n < 0n;
}
function isZero(n) {
  return n === 0n;
}
function bitLength(n) {
  if (isNegative(n)) {
    return n.toString(2).length - 1;
  } else {
    return n.toString(2).length;
  }
}
function u32(n) {
  const b = [];
  const v = toNumber(n);
  b.push(Number(v & 0xFFn));
  b.push(Number(v >> 8n & 0xFFn));
  b.push(Number(v >> 16n & 0xFFn));
  b.push(Number(v >> 24n & 0xFFn));
  return b;
}
function toUTF8Array(str) {
  var utf82 = [];
  for (var i = 0; i < str.length; i++) {
    var charcode = str.charCodeAt(i);
    if (charcode < 128) utf82.push(charcode);
    else if (charcode < 2048) {
      utf82.push(
        192 | charcode >> 6,
        128 | charcode & 63
      );
    } else if (charcode < 55296 || charcode >= 57344) {
      utf82.push(
        224 | charcode >> 12,
        128 | charcode >> 6 & 63,
        128 | charcode & 63
      );
    } else {
      i++;
      charcode = 65536 + ((charcode & 1023) << 10 | str.charCodeAt(i) & 1023);
      utf82.push(
        240 | charcode >> 18,
        128 | charcode >> 12 & 63,
        128 | charcode >> 6 & 63,
        128 | charcode & 63
      );
    }
  }
  return utf82;
}
function string(str) {
  const bytes = toUTF8Array(str);
  return [...varuint32(bytes.length), ...bytes];
}
function varuint(n) {
  const code = [];
  let v = toNumber(n);
  if (isNegative(v)) throw new Error("Number cannot be negative");
  while (!isZero(v)) {
    code.push(Number(v & 0x7Fn));
    v = v >> 7n;
  }
  if (code.length == 0) code.push(0);
  for (let i = 0; i < code.length - 1; i++) {
    code[i] = code[i] | 128;
  }
  return code;
}
function varint(_n) {
  let n, sign;
  const bits2 = bitLength(_n);
  if (_n < 0) {
    sign = true;
    n = (1n << BigInt(bits2)) + _n;
  } else {
    sign = false;
    n = toNumber(_n);
  }
  const paddingBits = 7 - bits2 % 7;
  const padding = (1n << BigInt(paddingBits)) - 1n << BigInt(bits2);
  const paddingMask = (1 << 7 - paddingBits) - 1 | 128;
  const code = varuint(n + padding);
  if (!sign) {
    code[code.length - 1] = code[code.length - 1] & paddingMask;
  }
  return code;
}
function varint32(n) {
  let v = toNumber(n);
  if (v > 0xFFFFFFFFn) throw new Error("Number too big");
  if (v > 0x7FFFFFFFn) v = v - 0x100000000n;
  if (v < -2147483648n) throw new Error("Number too small");
  return varint(v);
}
function varint64(n) {
  let v = toNumber(n);
  if (v > 0xFFFFFFFFFFFFFFFFn) throw new Error("Number too big");
  if (v > 0x7FFFFFFFFFFFFFFFn) v = v - 0x10000000000000000n;
  if (v < -9223372036854775808n) throw new Error("Number too small");
  return varint(v);
}
function varuint32(n) {
  let v = toNumber(n);
  if (v > 0xFFFFFFFFn) throw new Error("Number too big");
  return varuint(v);
}
function toHexString(byteArray) {
  return Array.from(byteArray, function(byte) {
    return ("0" + (byte & 255).toString(16)).slice(-2);
  }).join("");
}
var CodeBuilder = class {
  constructor(func) {
    this.func = func;
    this.functionName = func.functionName;
    this.module = func.module;
  }
  setLocal(localName, valCode) {
    const idx = this.func.localIdxByName[localName];
    if (idx === void 0)
      throw new Error(`Local Variable not defined: Function: ${this.functionName} local: ${localName} `);
    return [...valCode, 33, ...varuint32(idx)];
  }
  teeLocal(localName, valCode) {
    const idx = this.func.localIdxByName[localName];
    if (idx === void 0)
      throw new Error(`Local Variable not defined: Function: ${this.functionName} local: ${localName} `);
    return [...valCode, 34, ...varuint32(idx)];
  }
  getLocal(localName) {
    const idx = this.func.localIdxByName[localName];
    if (idx === void 0)
      throw new Error(`Local Variable not defined: Function: ${this.functionName} local: ${localName} `);
    return [32, ...varuint32(idx)];
  }
  i64_load8_s(idxCode, _offset, _align) {
    const offset = _offset || 0;
    const align = _align === void 0 ? 0 : _align;
    return [...idxCode, 48, align, ...varuint32(offset)];
  }
  i64_load8_u(idxCode, _offset, _align) {
    const offset = _offset || 0;
    const align = _align === void 0 ? 0 : _align;
    return [...idxCode, 49, align, ...varuint32(offset)];
  }
  i64_load16_s(idxCode, _offset, _align) {
    const offset = _offset || 0;
    const align = _align === void 0 ? 1 : _align;
    return [...idxCode, 50, align, ...varuint32(offset)];
  }
  i64_load16_u(idxCode, _offset, _align) {
    const offset = _offset || 0;
    const align = _align === void 0 ? 1 : _align;
    return [...idxCode, 51, align, ...varuint32(offset)];
  }
  i64_load32_s(idxCode, _offset, _align) {
    const offset = _offset || 0;
    const align = _align === void 0 ? 2 : _align;
    return [...idxCode, 52, align, ...varuint32(offset)];
  }
  i64_load32_u(idxCode, _offset, _align) {
    const offset = _offset || 0;
    const align = _align === void 0 ? 2 : _align;
    return [...idxCode, 53, align, ...varuint32(offset)];
  }
  i64_load(idxCode, _offset, _align) {
    const offset = _offset || 0;
    const align = _align === void 0 ? 3 : _align;
    return [...idxCode, 41, align, ...varuint32(offset)];
  }
  i64_store(idxCode, _offset, _align, _codeVal) {
    let offset, align, codeVal;
    if (Array.isArray(_offset)) {
      offset = 0;
      align = 3;
      codeVal = _offset;
    } else if (Array.isArray(_align)) {
      offset = _offset;
      align = 3;
      codeVal = _align;
    } else if (Array.isArray(_codeVal)) {
      offset = _offset;
      align = _align;
      codeVal = _codeVal;
    }
    return [...idxCode, ...codeVal, 55, align, ...varuint32(offset)];
  }
  i64_store32(idxCode, _offset, _align, _codeVal) {
    let offset, align, codeVal;
    if (Array.isArray(_offset)) {
      offset = 0;
      align = 2;
      codeVal = _offset;
    } else if (Array.isArray(_align)) {
      offset = _offset;
      align = 2;
      codeVal = _align;
    } else if (Array.isArray(_codeVal)) {
      offset = _offset;
      align = _align;
      codeVal = _codeVal;
    }
    return [...idxCode, ...codeVal, 62, align, ...varuint32(offset)];
  }
  i64_store16(idxCode, _offset, _align, _codeVal) {
    let offset, align, codeVal;
    if (Array.isArray(_offset)) {
      offset = 0;
      align = 1;
      codeVal = _offset;
    } else if (Array.isArray(_align)) {
      offset = _offset;
      align = 1;
      codeVal = _align;
    } else if (Array.isArray(_codeVal)) {
      offset = _offset;
      align = _align;
      codeVal = _codeVal;
    }
    return [...idxCode, ...codeVal, 61, align, ...varuint32(offset)];
  }
  i64_store8(idxCode, _offset, _align, _codeVal) {
    let offset, align, codeVal;
    if (Array.isArray(_offset)) {
      offset = 0;
      align = 0;
      codeVal = _offset;
    } else if (Array.isArray(_align)) {
      offset = _offset;
      align = 0;
      codeVal = _align;
    } else if (Array.isArray(_codeVal)) {
      offset = _offset;
      align = _align;
      codeVal = _codeVal;
    }
    return [...idxCode, ...codeVal, 60, align, ...varuint32(offset)];
  }
  i32_load8_s(idxCode, _offset, _align) {
    const offset = _offset || 0;
    const align = _align === void 0 ? 0 : _align;
    return [...idxCode, 44, align, ...varuint32(offset)];
  }
  i32_load8_u(idxCode, _offset, _align) {
    const offset = _offset || 0;
    const align = _align === void 0 ? 0 : _align;
    return [...idxCode, 45, align, ...varuint32(offset)];
  }
  i32_load16_s(idxCode, _offset, _align) {
    const offset = _offset || 0;
    const align = _align === void 0 ? 1 : _align;
    return [...idxCode, 46, align, ...varuint32(offset)];
  }
  i32_load16_u(idxCode, _offset, _align) {
    const offset = _offset || 0;
    const align = _align === void 0 ? 1 : _align;
    return [...idxCode, 47, align, ...varuint32(offset)];
  }
  i32_load(idxCode, _offset, _align) {
    const offset = _offset || 0;
    const align = _align === void 0 ? 2 : _align;
    return [...idxCode, 40, align, ...varuint32(offset)];
  }
  i32_store(idxCode, _offset, _align, _codeVal) {
    let offset, align, codeVal;
    if (Array.isArray(_offset)) {
      offset = 0;
      align = 2;
      codeVal = _offset;
    } else if (Array.isArray(_align)) {
      offset = _offset;
      align = 2;
      codeVal = _align;
    } else if (Array.isArray(_codeVal)) {
      offset = _offset;
      align = _align;
      codeVal = _codeVal;
    }
    return [...idxCode, ...codeVal, 54, align, ...varuint32(offset)];
  }
  i32_store16(idxCode, _offset, _align, _codeVal) {
    let offset, align, codeVal;
    if (Array.isArray(_offset)) {
      offset = 0;
      align = 1;
      codeVal = _offset;
    } else if (Array.isArray(_align)) {
      offset = _offset;
      align = 1;
      codeVal = _align;
    } else if (Array.isArray(_codeVal)) {
      offset = _offset;
      align = _align;
      codeVal = _codeVal;
    }
    return [...idxCode, ...codeVal, 59, align, ...varuint32(offset)];
  }
  i32_store8(idxCode, _offset, _align, _codeVal) {
    let offset, align, codeVal;
    if (Array.isArray(_offset)) {
      offset = 0;
      align = 0;
      codeVal = _offset;
    } else if (Array.isArray(_align)) {
      offset = _offset;
      align = 0;
      codeVal = _align;
    } else if (Array.isArray(_codeVal)) {
      offset = _offset;
      align = _align;
      codeVal = _codeVal;
    }
    return [...idxCode, ...codeVal, 58, align, ...varuint32(offset)];
  }
  call(fnName, ...args) {
    const idx = this.module.functionIdxByName[fnName];
    if (idx === void 0)
      throw new Error(`Function not defined: Function: ${fnName}`);
    return [...[].concat(...args), 16, ...varuint32(idx)];
  }
  call_indirect(fnIdx, ...args) {
    return [...[].concat(...args), ...fnIdx, 17, 0, 0];
  }
  if(condCode, thenCode, elseCode) {
    if (elseCode) {
      return [...condCode, 4, 64, ...thenCode, 5, ...elseCode, 11];
    } else {
      return [...condCode, 4, 64, ...thenCode, 11];
    }
  }
  block(bCode) {
    return [2, 64, ...bCode, 11];
  }
  loop(...args) {
    return [3, 64, ...[].concat(...[...args]), 11];
  }
  br_if(relPath, condCode) {
    return [...condCode, 13, ...varuint32(relPath)];
  }
  br(relPath) {
    return [12, ...varuint32(relPath)];
  }
  ret(rCode) {
    return [...rCode, 15];
  }
  drop(dCode) {
    return [...dCode, 26];
  }
  i64_const(num) {
    return [66, ...varint64(num)];
  }
  i32_const(num) {
    return [65, ...varint32(num)];
  }
  i64_eqz(opcode) {
    return [...opcode, 80];
  }
  i64_eq(op1code, op2code) {
    return [...op1code, ...op2code, 81];
  }
  i64_ne(op1code, op2code) {
    return [...op1code, ...op2code, 82];
  }
  i64_lt_s(op1code, op2code) {
    return [...op1code, ...op2code, 83];
  }
  i64_lt_u(op1code, op2code) {
    return [...op1code, ...op2code, 84];
  }
  i64_gt_s(op1code, op2code) {
    return [...op1code, ...op2code, 85];
  }
  i64_gt_u(op1code, op2code) {
    return [...op1code, ...op2code, 86];
  }
  i64_le_s(op1code, op2code) {
    return [...op1code, ...op2code, 87];
  }
  i64_le_u(op1code, op2code) {
    return [...op1code, ...op2code, 88];
  }
  i64_ge_s(op1code, op2code) {
    return [...op1code, ...op2code, 89];
  }
  i64_ge_u(op1code, op2code) {
    return [...op1code, ...op2code, 90];
  }
  i64_add(op1code, op2code) {
    return [...op1code, ...op2code, 124];
  }
  i64_sub(op1code, op2code) {
    return [...op1code, ...op2code, 125];
  }
  i64_mul(op1code, op2code) {
    return [...op1code, ...op2code, 126];
  }
  i64_div_s(op1code, op2code) {
    return [...op1code, ...op2code, 127];
  }
  i64_div_u(op1code, op2code) {
    return [...op1code, ...op2code, 128];
  }
  i64_rem_s(op1code, op2code) {
    return [...op1code, ...op2code, 129];
  }
  i64_rem_u(op1code, op2code) {
    return [...op1code, ...op2code, 130];
  }
  i64_and(op1code, op2code) {
    return [...op1code, ...op2code, 131];
  }
  i64_or(op1code, op2code) {
    return [...op1code, ...op2code, 132];
  }
  i64_xor(op1code, op2code) {
    return [...op1code, ...op2code, 133];
  }
  i64_shl(op1code, op2code) {
    return [...op1code, ...op2code, 134];
  }
  i64_shr_s(op1code, op2code) {
    return [...op1code, ...op2code, 135];
  }
  i64_shr_u(op1code, op2code) {
    return [...op1code, ...op2code, 136];
  }
  i64_extend_i32_s(op1code) {
    return [...op1code, 172];
  }
  i64_extend_i32_u(op1code) {
    return [...op1code, 173];
  }
  i64_clz(op1code) {
    return [...op1code, 121];
  }
  i64_ctz(op1code) {
    return [...op1code, 122];
  }
  i32_eqz(op1code) {
    return [...op1code, 69];
  }
  i32_eq(op1code, op2code) {
    return [...op1code, ...op2code, 70];
  }
  i32_ne(op1code, op2code) {
    return [...op1code, ...op2code, 71];
  }
  i32_lt_s(op1code, op2code) {
    return [...op1code, ...op2code, 72];
  }
  i32_lt_u(op1code, op2code) {
    return [...op1code, ...op2code, 73];
  }
  i32_gt_s(op1code, op2code) {
    return [...op1code, ...op2code, 74];
  }
  i32_gt_u(op1code, op2code) {
    return [...op1code, ...op2code, 75];
  }
  i32_le_s(op1code, op2code) {
    return [...op1code, ...op2code, 76];
  }
  i32_le_u(op1code, op2code) {
    return [...op1code, ...op2code, 77];
  }
  i32_ge_s(op1code, op2code) {
    return [...op1code, ...op2code, 78];
  }
  i32_ge_u(op1code, op2code) {
    return [...op1code, ...op2code, 79];
  }
  i32_add(op1code, op2code) {
    return [...op1code, ...op2code, 106];
  }
  i32_sub(op1code, op2code) {
    return [...op1code, ...op2code, 107];
  }
  i32_mul(op1code, op2code) {
    return [...op1code, ...op2code, 108];
  }
  i32_div_s(op1code, op2code) {
    return [...op1code, ...op2code, 109];
  }
  i32_div_u(op1code, op2code) {
    return [...op1code, ...op2code, 110];
  }
  i32_rem_s(op1code, op2code) {
    return [...op1code, ...op2code, 111];
  }
  i32_rem_u(op1code, op2code) {
    return [...op1code, ...op2code, 112];
  }
  i32_and(op1code, op2code) {
    return [...op1code, ...op2code, 113];
  }
  i32_or(op1code, op2code) {
    return [...op1code, ...op2code, 114];
  }
  i32_xor(op1code, op2code) {
    return [...op1code, ...op2code, 115];
  }
  i32_shl(op1code, op2code) {
    return [...op1code, ...op2code, 116];
  }
  i32_shr_s(op1code, op2code) {
    return [...op1code, ...op2code, 117];
  }
  i32_shr_u(op1code, op2code) {
    return [...op1code, ...op2code, 118];
  }
  i32_rotl(op1code, op2code) {
    return [...op1code, ...op2code, 119];
  }
  i32_rotr(op1code, op2code) {
    return [...op1code, ...op2code, 120];
  }
  i32_wrap_i64(op1code) {
    return [...op1code, 167];
  }
  i32_clz(op1code) {
    return [...op1code, 103];
  }
  i32_ctz(op1code) {
    return [...op1code, 104];
  }
  unreachable() {
    return [0];
  }
  current_memory() {
    return [63, 0];
  }
  comment() {
    return [];
  }
};
var typeCodes = {
  "i32": 127,
  "i64": 126,
  "f32": 125,
  "f64": 124,
  "anyfunc": 112,
  "func": 96,
  "emptyblock": 64
};
var FunctionBuilder = class {
  constructor(module, fnName, fnType, moduleName, fieldName) {
    if (fnType == "import") {
      this.fnType = "import";
      this.moduleName = moduleName;
      this.fieldName = fieldName;
    } else if (fnType == "internal") {
      this.fnType = "internal";
    } else {
      throw new Error("Invalid function fnType: " + fnType);
    }
    this.module = module;
    this.fnName = fnName;
    this.params = [];
    this.locals = [];
    this.localIdxByName = {};
    this.code = [];
    this.returnType = null;
    this.nextLocal = 0;
  }
  addParam(paramName, paramType) {
    if (this.localIdxByName[paramName])
      throw new Error(`param already exists. Function: ${this.fnName}, Param: ${paramName} `);
    const idx = this.nextLocal++;
    this.localIdxByName[paramName] = idx;
    this.params.push({
      type: paramType
    });
  }
  addLocal(localName, localType, _length) {
    const length = _length || 1;
    if (this.localIdxByName[localName])
      throw new Error(`local already exists. Function: ${this.fnName}, Param: ${localName} `);
    const idx = this.nextLocal++;
    this.localIdxByName[localName] = idx;
    this.locals.push({
      type: localType,
      length
    });
  }
  setReturnType(returnType) {
    if (this.returnType)
      throw new Error(`returnType already defined. Function: ${this.fnName}`);
    this.returnType = returnType;
  }
  getSignature() {
    const params = [...varuint32(this.params.length), ...this.params.map((p) => typeCodes[p.type])];
    const returns = this.returnType ? [1, typeCodes[this.returnType]] : [0];
    return [96, ...params, ...returns];
  }
  getBody() {
    const locals = this.locals.map((l) => [
      ...varuint32(l.length),
      typeCodes[l.type]
    ]);
    const body = [
      ...varuint32(this.locals.length),
      ...[].concat(...locals),
      ...this.code,
      11
    ];
    return [
      ...varuint32(body.length),
      ...body
    ];
  }
  addCode(...code) {
    this.code.push(...[].concat(...[...code]));
  }
  getCodeBuilder() {
    return new CodeBuilder(this);
  }
};
var ModuleBuilder = class {
  constructor() {
    this.functions = [];
    this.functionIdxByName = {};
    this.nImportFunctions = 0;
    this.nInternalFunctions = 0;
    this.memory = {
      pagesSize: 1,
      moduleName: "env",
      fieldName: "memory"
    };
    this.free = 8;
    this.datas = [];
    this.modules = {};
    this.exports = [];
    this.functionsTable = [];
  }
  build() {
    this._setSignatures();
    return new Uint8Array([
      ...u32(1836278016),
      ...u32(1),
      ...this._buildType(),
      ...this._buildImport(),
      ...this._buildFunctionDeclarations(),
      ...this._buildFunctionsTable(),
      ...this._buildExports(),
      ...this._buildElements(),
      ...this._buildCode(),
      ...this._buildData()
    ]);
  }
  addFunction(fnName) {
    if (typeof this.functionIdxByName[fnName] !== "undefined")
      throw new Error(`Function already defined: ${fnName}`);
    const idx = this.functions.length;
    this.functionIdxByName[fnName] = idx;
    this.functions.push(new FunctionBuilder(this, fnName, "internal"));
    this.nInternalFunctions++;
    return this.functions[idx];
  }
  addIimportFunction(fnName, moduleName, _fieldName) {
    if (typeof this.functionIdxByName[fnName] !== "undefined")
      throw new Error(`Function already defined: ${fnName}`);
    if (this.functions.length > 0 && this.functions[this.functions.length - 1].type == "internal")
      throw new Error(`Import functions must be declared before internal: ${fnName}`);
    let fieldName = _fieldName || fnName;
    const idx = this.functions.length;
    this.functionIdxByName[fnName] = idx;
    this.functions.push(new FunctionBuilder(this, fnName, "import", moduleName, fieldName));
    this.nImportFunctions++;
    return this.functions[idx];
  }
  setMemory(pagesSize, moduleName, fieldName) {
    this.memory = {
      pagesSize,
      moduleName: moduleName || "env",
      fieldName: fieldName || "memory"
    };
  }
  exportFunction(fnName, _exportName) {
    const exportName = _exportName || fnName;
    if (typeof this.functionIdxByName[fnName] === "undefined")
      throw new Error(`Function not defined: ${fnName}`);
    const idx = this.functionIdxByName[fnName];
    if (exportName != fnName) {
      this.functionIdxByName[exportName] = idx;
    }
    this.exports.push({
      exportName,
      idx
    });
  }
  addFunctionToTable(fnName) {
    const idx = this.functionIdxByName[fnName];
    this.functionsTable.push(idx);
  }
  addData(offset, bytes) {
    this.datas.push({
      offset,
      bytes
    });
  }
  alloc(a, b) {
    let size;
    let bytes;
    if ((Array.isArray(a) || ArrayBuffer.isView(a)) && typeof b === "undefined") {
      size = a.length;
      bytes = a;
    } else {
      size = a;
      bytes = b;
    }
    size = (size - 1 >> 3) + 1 << 3;
    const p = this.free;
    this.free += size;
    if (bytes) {
      this.addData(p, bytes);
    }
    return p;
  }
  allocString(s) {
    const encoder = new globalThis.TextEncoder();
    const uint8array = encoder.encode(s);
    return this.alloc([...uint8array, 0]);
  }
  _setSignatures() {
    this.signatures = [];
    const signatureIdxByName = {};
    if (this.functionsTable.length > 0) {
      const signature = this.functions[this.functionsTable[0]].getSignature();
      const signatureName = "s_" + toHexString(signature);
      signatureIdxByName[signatureName] = 0;
      this.signatures.push(signature);
    }
    for (let i = 0; i < this.functions.length; i++) {
      const signature = this.functions[i].getSignature();
      const signatureName = "s_" + toHexString(signature);
      if (typeof signatureIdxByName[signatureName] === "undefined") {
        signatureIdxByName[signatureName] = this.signatures.length;
        this.signatures.push(signature);
      }
      this.functions[i].signatureIdx = signatureIdxByName[signatureName];
    }
  }
  _buildSection(sectionType, section) {
    return [sectionType, ...varuint32(section.length), ...section];
  }
  _buildType() {
    return this._buildSection(
      1,
      [
        ...varuint32(this.signatures.length),
        ...[].concat(...this.signatures)
      ]
    );
  }
  _buildImport() {
    const entries = [];
    entries.push([
      ...string(this.memory.moduleName),
      ...string(this.memory.fieldName),
      2,
      0,
      //Flags no init valua
      ...varuint32(this.memory.pagesSize)
    ]);
    for (let i = 0; i < this.nImportFunctions; i++) {
      entries.push([
        ...string(this.functions[i].moduleName),
        ...string(this.functions[i].fieldName),
        0,
        ...varuint32(this.functions[i].signatureIdx)
      ]);
    }
    return this._buildSection(
      2,
      varuint32(entries.length).concat(...entries)
    );
  }
  _buildFunctionDeclarations() {
    const entries = [];
    for (let i = this.nImportFunctions; i < this.nImportFunctions + this.nInternalFunctions; i++) {
      entries.push(...varuint32(this.functions[i].signatureIdx));
    }
    return this._buildSection(
      3,
      [
        ...varuint32(entries.length),
        ...[...entries]
      ]
    );
  }
  _buildFunctionsTable() {
    if (this.functionsTable.length == 0) return [];
    return this._buildSection(
      4,
      [
        ...varuint32(1),
        112,
        0,
        ...varuint32(this.functionsTable.length)
      ]
    );
  }
  _buildElements() {
    if (this.functionsTable.length == 0) return [];
    const entries = [];
    for (let i = 0; i < this.functionsTable.length; i++) {
      entries.push(...varuint32(this.functionsTable[i]));
    }
    return this._buildSection(
      9,
      [
        ...varuint32(1),
        // 1 entry
        ...varuint32(0),
        // Table (0 in MVP)
        65,
        // offset 0
        ...varint32(0),
        11,
        ...varuint32(this.functionsTable.length),
        // Number of elements
        ...[...entries]
      ]
    );
  }
  _buildExports() {
    const entries = [];
    for (let i = 0; i < this.exports.length; i++) {
      entries.push([
        ...string(this.exports[i].exportName),
        0,
        ...varuint32(this.exports[i].idx)
      ]);
    }
    return this._buildSection(
      7,
      varuint32(entries.length).concat(...entries)
    );
  }
  _buildCode() {
    const entries = [];
    for (let i = this.nImportFunctions; i < this.nImportFunctions + this.nInternalFunctions; i++) {
      entries.push(this.functions[i].getBody());
    }
    return this._buildSection(
      10,
      varuint32(entries.length).concat(...entries)
    );
  }
  _buildData() {
    const entries = [];
    entries.push([
      0,
      65,
      0,
      11,
      4,
      ...u32(this.free)
    ]);
    for (let i = 0; i < this.datas.length; i++) {
      entries.push([
        0,
        65,
        ...varint32(this.datas[i].offset),
        11,
        ...varuint32(this.datas[i].bytes.length),
        ...this.datas[i].bytes
      ]);
    }
    return this._buildSection(
      11,
      varuint32(entries.length).concat(...entries)
    );
  }
};
globalThis.curve_bn128 = null;
async function buildBn128(singleThread, plugins) {
  if (!singleThread && globalThis.curve_bn128) return globalThis.curve_bn128;
  const moduleBuilder = new ModuleBuilder();
  moduleBuilder.setMemory(25);
  buildBn128$1(moduleBuilder);
  if (plugins) plugins(moduleBuilder);
  const bn128wasm = {};
  bn128wasm.code = moduleBuilder.build();
  bn128wasm.pq = moduleBuilder.modules.f1m.pq;
  bn128wasm.pr = moduleBuilder.modules.frm.pq;
  bn128wasm.pG1gen = moduleBuilder.modules.bn128.pG1gen;
  bn128wasm.pG1zero = moduleBuilder.modules.bn128.pG1zero;
  bn128wasm.pG1b = moduleBuilder.modules.bn128.pG1b;
  bn128wasm.pG2gen = moduleBuilder.modules.bn128.pG2gen;
  bn128wasm.pG2zero = moduleBuilder.modules.bn128.pG2zero;
  bn128wasm.pG2b = moduleBuilder.modules.bn128.pG2b;
  bn128wasm.pOneT = moduleBuilder.modules.bn128.pOneT;
  bn128wasm.prePSize = moduleBuilder.modules.bn128.prePSize;
  bn128wasm.preQSize = moduleBuilder.modules.bn128.preQSize;
  bn128wasm.n8q = 32;
  bn128wasm.n8r = 32;
  bn128wasm.q = moduleBuilder.modules.bn128.q;
  bn128wasm.r = moduleBuilder.modules.bn128.r;
  const params = {
    name: "bn128",
    wasm: bn128wasm,
    q: e("21888242871839275222246405745257275088696311157297823662689037894645226208583"),
    r: e("21888242871839275222246405745257275088548364400416034343698204186575808495617"),
    n8q: 32,
    n8r: 32,
    cofactorG2: e("30644e72e131a029b85045b68181585e06ceecda572a2489345f2299c0f9fa8d", 16),
    singleThread: singleThread ? true : false
  };
  const curve2 = await buildEngine(params);
  curve2.terminate = async function() {
    if (!params.singleThread) {
      globalThis.curve_bn128 = null;
      await this.tm.terminate();
    }
  };
  if (!singleThread) {
    globalThis.curve_bn128 = curve2;
  }
  return curve2;
}
globalThis.curve_bls12381 = null;
async function buildBls12381(singleThread, plugins) {
  if (!singleThread && globalThis.curve_bls12381) return globalThis.curve_bls12381;
  const moduleBuilder = new ModuleBuilder();
  moduleBuilder.setMemory(25);
  buildBls12381$1(moduleBuilder);
  if (plugins) plugins(moduleBuilder);
  const bls12381wasm = {};
  bls12381wasm.code = moduleBuilder.build();
  bls12381wasm.pq = moduleBuilder.modules.f1m.pq;
  bls12381wasm.pr = moduleBuilder.modules.frm.pq;
  bls12381wasm.pG1gen = moduleBuilder.modules.bls12381.pG1gen;
  bls12381wasm.pG1zero = moduleBuilder.modules.bls12381.pG1zero;
  bls12381wasm.pG1b = moduleBuilder.modules.bls12381.pG1b;
  bls12381wasm.pG2gen = moduleBuilder.modules.bls12381.pG2gen;
  bls12381wasm.pG2zero = moduleBuilder.modules.bls12381.pG2zero;
  bls12381wasm.pG2b = moduleBuilder.modules.bls12381.pG2b;
  bls12381wasm.pOneT = moduleBuilder.modules.bls12381.pOneT;
  bls12381wasm.prePSize = moduleBuilder.modules.bls12381.prePSize;
  bls12381wasm.preQSize = moduleBuilder.modules.bls12381.preQSize;
  bls12381wasm.n8q = 48;
  bls12381wasm.n8r = 32;
  bls12381wasm.q = moduleBuilder.modules.bls12381.q;
  bls12381wasm.r = moduleBuilder.modules.bls12381.r;
  const params = {
    name: "bls12381",
    wasm: bls12381wasm,
    q: e("1a0111ea397fe69a4b1ba7b6434bacd764774b84f38512bf6730d2a0f6b0f6241eabfffeb153ffffb9feffffffffaaab", 16),
    r: e("73eda753299d7d483339d80809a1d80553bda402fffe5bfeffffffff00000001", 16),
    n8q: 48,
    n8r: 32,
    cofactorG1: e("0x396c8c005555e1568c00aaab0000aaab", 16),
    cofactorG2: e("0x5d543a95414e7f1091d50792876a202cd91de4547085abaa68a205b2e5a7ddfa628f1cb4d9e82ef21537e293a6691ae1616ec6e786f0c70cf1c38e31c7238e5", 16),
    singleThread: singleThread ? true : false
  };
  const curve2 = await buildEngine(params);
  curve2.terminate = async function() {
    if (!params.singleThread) {
      globalThis.curve_bls12381 = null;
      await this.tm.terminate();
    }
  };
  if (!singleThread) {
    globalThis.curve_bls12381 = curve2;
  }
  return curve2;
}
var bls12381r = e("73eda753299d7d483339d80809a1d80553bda402fffe5bfeffffffff00000001", 16);
var bn128r = e("21888242871839275222246405745257275088548364400416034343698204186575808495617");
var bls12381q = e("1a0111ea397fe69a4b1ba7b6434bacd764774b84f38512bf6730d2a0f6b0f6241eabfffeb153ffffb9feffffffffaaab", 16);
var bn128q = e("21888242871839275222246405745257275088696311157297823662689037894645226208583");
var Scalar = _Scalar;
var utils = _utils;

// node_modules/snarkjs/build/browser.esm.js
var fs = {};
async function open(fileName, openFlags, cacheSize, pageSize) {
  cacheSize = cacheSize || 4096 * 64;
  if (typeof openFlags !== "number" && ["w+", "wx+", "r", "ax+", "a+"].indexOf(openFlags) < 0)
    throw new Error("Invalid open option");
  const fd = await fs.promises.open(fileName, openFlags);
  const stats = await fd.stat();
  return new FastFile(fd, stats, cacheSize, pageSize, fileName);
}
var FastFile = class {
  constructor(fd, stats, cacheSize, pageSize, fileName) {
    this.fileName = fileName;
    this.fd = fd;
    this.pos = 0;
    this.pageSize = pageSize || 1 << 8;
    while (this.pageSize < stats.blksize) {
      this.pageSize *= 2;
    }
    this.totalSize = stats.size;
    this.totalPages = Math.floor((stats.size - 1) / this.pageSize) + 1;
    this.maxPagesLoaded = Math.floor(cacheSize / this.pageSize) + 1;
    this.pages = {};
    this.pendingLoads = [];
    this.writing = false;
    this.reading = false;
    this.avBuffs = [];
    this.history = {};
  }
  _loadPage(p) {
    const self2 = this;
    const P = new Promise((resolve, reject) => {
      self2.pendingLoads.push({
        page: p,
        resolve,
        reject
      });
    });
    self2.__statusPage("After Load request: ", p);
    return P;
  }
  __statusPage(s, p) {
    const logEntry = [];
    const self2 = this;
    if (!self2.logHistory) return;
    logEntry.push("==" + s + " " + p);
    let S = "";
    for (let i = 0; i < self2.pendingLoads.length; i++) {
      if (self2.pendingLoads[i].page == p) S = S + " " + i;
    }
    if (S) logEntry.push("Pending loads:" + S);
    if (typeof self2.pages[p] != "undefined") {
      const page = self2.pages[p];
      logEntry.push("Loaded");
      logEntry.push("pendingOps: " + page.pendingOps);
      if (page.loading) logEntry.push("loading: " + page.loading);
      if (page.writing) logEntry.push("writing");
      if (page.dirty) logEntry.push("dirty");
    }
    logEntry.push("==");
    if (!self2.history[p]) self2.history[p] = [];
    self2.history[p].push(logEntry);
  }
  __printHistory(p) {
    const self2 = this;
    if (!self2.history[p]) console.log("Empty History ", p);
    console.log("History " + p);
    for (let i = 0; i < self2.history[p].length; i++) {
      for (let j = 0; j < self2.history[p][i].length; j++) {
        console.log("-> " + self2.history[p][i][j]);
      }
    }
  }
  _triggerLoad() {
    const self2 = this;
    if (self2.reading) return;
    if (self2.pendingLoads.length == 0) return;
    const pageIdxs = Object.keys(self2.pages);
    const deletablePages = [];
    for (let i = 0; i < pageIdxs.length; i++) {
      const page = self2.pages[parseInt(pageIdxs[i])];
      if (page.dirty == false && page.pendingOps == 0 && !page.writing && !page.loading) deletablePages.push(parseInt(pageIdxs[i]));
    }
    let freePages = self2.maxPagesLoaded - pageIdxs.length;
    const ops = [];
    while (self2.pendingLoads.length > 0 && (typeof self2.pages[self2.pendingLoads[0].page] != "undefined" || (freePages > 0 || deletablePages.length > 0))) {
      const load = self2.pendingLoads.shift();
      if (typeof self2.pages[load.page] != "undefined") {
        self2.pages[load.page].pendingOps++;
        const idx = deletablePages.indexOf(load.page);
        if (idx >= 0) deletablePages.splice(idx, 1);
        if (self2.pages[load.page].loading) {
          self2.pages[load.page].loading.push(load);
        } else {
          load.resolve();
        }
        self2.__statusPage("After Load (cached): ", load.page);
      } else {
        if (freePages) {
          freePages--;
        } else {
          const fp = deletablePages.shift();
          self2.__statusPage("Before Unload: ", fp);
          self2.avBuffs.unshift(self2.pages[fp]);
          delete self2.pages[fp];
          self2.__statusPage("After Unload: ", fp);
        }
        if (load.page >= self2.totalPages) {
          self2.pages[load.page] = getNewPage();
          load.resolve();
          self2.__statusPage("After Load (new): ", load.page);
        } else {
          self2.reading = true;
          self2.pages[load.page] = getNewPage();
          self2.pages[load.page].loading = [load];
          ops.push(self2.fd.read(self2.pages[load.page].buff, 0, self2.pageSize, load.page * self2.pageSize).then((res) => {
            self2.pages[load.page].size = res.bytesRead;
            const loading = self2.pages[load.page].loading;
            delete self2.pages[load.page].loading;
            for (let i = 0; i < loading.length; i++) {
              loading[i].resolve();
            }
            self2.__statusPage("After Load (loaded): ", load.page);
            return res;
          }, (err) => {
            load.reject(err);
          }));
          self2.__statusPage("After Load (loading): ", load.page);
        }
      }
    }
    Promise.all(ops).then(() => {
      self2.reading = false;
      if (self2.pendingLoads.length > 0) setImmediate(self2._triggerLoad.bind(self2));
      self2._tryClose();
    });
    function getNewPage() {
      if (self2.avBuffs.length > 0) {
        const p = self2.avBuffs.shift();
        p.dirty = false;
        p.pendingOps = 1;
        p.size = 0;
        return p;
      } else {
        return {
          dirty: false,
          buff: new Uint8Array(self2.pageSize),
          pendingOps: 1,
          size: 0
        };
      }
    }
  }
  _triggerWrite() {
    const self2 = this;
    if (self2.writing) return;
    const pageIdxs = Object.keys(self2.pages);
    const ops = [];
    for (let i = 0; i < pageIdxs.length; i++) {
      const page = self2.pages[parseInt(pageIdxs[i])];
      if (page.dirty) {
        page.dirty = false;
        page.writing = true;
        self2.writing = true;
        ops.push(self2.fd.write(page.buff, 0, page.size, parseInt(pageIdxs[i]) * self2.pageSize).then(() => {
          page.writing = false;
          return;
        }, (err) => {
          console.log("ERROR Writing: " + err);
          self2.error = err;
          self2._tryClose();
        }));
      }
    }
    if (self2.writing) {
      Promise.all(ops).then(() => {
        self2.writing = false;
        setImmediate(self2._triggerWrite.bind(self2));
        self2._tryClose();
        if (self2.pendingLoads.length > 0) setImmediate(self2._triggerLoad.bind(self2));
      });
    }
  }
  _getDirtyPage() {
    for (let p in this.pages) {
      if (this.pages[p].dirty) return p;
    }
    return -1;
  }
  async write(buff, pos) {
    if (buff.byteLength == 0) return;
    const self2 = this;
    if (typeof pos == "undefined") pos = self2.pos;
    self2.pos = pos + buff.byteLength;
    if (self2.totalSize < pos + buff.byteLength) self2.totalSize = pos + buff.byteLength;
    if (self2.pendingClose)
      throw new Error("Writing a closing file");
    const firstPage = Math.floor(pos / self2.pageSize);
    const lastPage = Math.floor((pos + buff.byteLength - 1) / self2.pageSize);
    const pagePromises = [];
    for (let i = firstPage; i <= lastPage; i++) pagePromises.push(self2._loadPage(i));
    self2._triggerLoad();
    let p = firstPage;
    let o = pos % self2.pageSize;
    let r = buff.byteLength;
    while (r > 0) {
      await pagePromises[p - firstPage];
      const l = o + r > self2.pageSize ? self2.pageSize - o : r;
      const srcView = buff.slice(buff.byteLength - r, buff.byteLength - r + l);
      const dstView = new Uint8Array(self2.pages[p].buff.buffer, o, l);
      dstView.set(srcView);
      self2.pages[p].dirty = true;
      self2.pages[p].pendingOps--;
      self2.pages[p].size = Math.max(o + l, self2.pages[p].size);
      if (p >= self2.totalPages) {
        self2.totalPages = p + 1;
      }
      r = r - l;
      p++;
      o = 0;
      if (!self2.writing) setImmediate(self2._triggerWrite.bind(self2));
    }
  }
  async read(len, pos) {
    const self2 = this;
    let buff = new Uint8Array(len);
    await self2.readToBuffer(buff, 0, len, pos);
    return buff;
  }
  async readToBuffer(buffDst, offset, len, pos) {
    if (len == 0) {
      return;
    }
    const self2 = this;
    if (len > self2.pageSize * self2.maxPagesLoaded * 0.8) {
      const cacheSize = Math.floor(len * 1.1);
      this.maxPagesLoaded = Math.floor(cacheSize / self2.pageSize) + 1;
    }
    if (typeof pos == "undefined") pos = self2.pos;
    self2.pos = pos + len;
    if (self2.pendingClose)
      throw new Error("Reading a closing file");
    const firstPage = Math.floor(pos / self2.pageSize);
    const lastPage = Math.floor((pos + len - 1) / self2.pageSize);
    const pagePromises = [];
    for (let i = firstPage; i <= lastPage; i++) pagePromises.push(self2._loadPage(i));
    self2._triggerLoad();
    let p = firstPage;
    let o = pos % self2.pageSize;
    let r = pos + len > self2.totalSize ? len - (pos + len - self2.totalSize) : len;
    while (r > 0) {
      await pagePromises[p - firstPage];
      self2.__statusPage("After Await (read): ", p);
      const l = o + r > self2.pageSize ? self2.pageSize - o : r;
      const srcView = new Uint8Array(self2.pages[p].buff.buffer, self2.pages[p].buff.byteOffset + o, l);
      buffDst.set(srcView, offset + len - r);
      self2.pages[p].pendingOps--;
      self2.__statusPage("After Op done: ", p);
      r = r - l;
      p++;
      o = 0;
      if (self2.pendingLoads.length > 0) setImmediate(self2._triggerLoad.bind(self2));
    }
    this.pos = pos + len;
  }
  _tryClose() {
    const self2 = this;
    if (!self2.pendingClose) return;
    if (self2.error) {
      self2.pendingCloseReject(self2.error);
    }
    const p = self2._getDirtyPage();
    if (p >= 0 || self2.writing || self2.reading || self2.pendingLoads.length > 0) return;
    self2.pendingClose();
  }
  close() {
    const self2 = this;
    if (self2.pendingClose)
      throw new Error("Closing the file twice");
    return new Promise((resolve, reject) => {
      self2.pendingClose = resolve;
      self2.pendingCloseReject = reject;
      self2._tryClose();
    }).then(() => {
      self2.fd.close();
    }, (err) => {
      self2.fd.close();
      throw err;
    });
  }
  async discard() {
    const self2 = this;
    await self2.close();
    await fs.promises.unlink(this.fileName);
  }
  async writeULE32(v, pos) {
    const self2 = this;
    const tmpBuff322 = new Uint8Array(4);
    const tmpBuff32v2 = new DataView(tmpBuff322.buffer);
    tmpBuff32v2.setUint32(0, v, true);
    await self2.write(tmpBuff322, pos);
  }
  async writeUBE32(v, pos) {
    const self2 = this;
    const tmpBuff322 = new Uint8Array(4);
    const tmpBuff32v2 = new DataView(tmpBuff322.buffer);
    tmpBuff32v2.setUint32(0, v, false);
    await self2.write(tmpBuff322, pos);
  }
  async writeULE64(v, pos) {
    const self2 = this;
    const tmpBuff642 = new Uint8Array(8);
    const tmpBuff64v2 = new DataView(tmpBuff642.buffer);
    tmpBuff64v2.setUint32(0, v & 4294967295, true);
    tmpBuff64v2.setUint32(4, Math.floor(v / 4294967296), true);
    await self2.write(tmpBuff642, pos);
  }
  async readULE32(pos) {
    const self2 = this;
    const b = await self2.read(4, pos);
    const view = new Uint32Array(b.buffer);
    return view[0];
  }
  async readUBE32(pos) {
    const self2 = this;
    const b = await self2.read(4, pos);
    const view = new DataView(b.buffer);
    return view.getUint32(0, false);
  }
  async readULE64(pos) {
    const self2 = this;
    const b = await self2.read(8, pos);
    const view = new Uint32Array(b.buffer);
    return view[1] * 4294967296 + view[0];
  }
  async readString(pos) {
    const self2 = this;
    if (self2.pendingClose) {
      throw new Error("Reading a closing file");
    }
    let currentPosition = typeof pos == "undefined" ? self2.pos : pos;
    let currentPage = Math.floor(currentPosition / self2.pageSize);
    let endOfStringFound = false;
    let str = "";
    while (!endOfStringFound) {
      let pagePromise = self2._loadPage(currentPage);
      self2._triggerLoad();
      await pagePromise;
      self2.__statusPage("After Await (read): ", currentPage);
      let offsetOnPage = currentPosition % self2.pageSize;
      const dataArray = new Uint8Array(
        self2.pages[currentPage].buff.buffer,
        self2.pages[currentPage].buff.byteOffset + offsetOnPage,
        self2.pageSize - offsetOnPage
      );
      let indexEndOfString = dataArray.findIndex((element) => element === 0);
      endOfStringFound = indexEndOfString !== -1;
      if (endOfStringFound) {
        str += new TextDecoder().decode(dataArray.slice(0, indexEndOfString));
        self2.pos = currentPage * this.pageSize + offsetOnPage + indexEndOfString + 1;
      } else {
        str += new TextDecoder().decode(dataArray);
        self2.pos = currentPage * this.pageSize + offsetOnPage + dataArray.length;
      }
      self2.pages[currentPage].pendingOps--;
      self2.__statusPage("After Op done: ", currentPage);
      currentPosition = self2.pos;
      currentPage++;
      if (self2.pendingLoads.length > 0) setImmediate(self2._triggerLoad.bind(self2));
    }
    return str;
  }
};
function createNew$1(o) {
  const initialSize = o.initialSize || 1 << 20;
  const fd = new MemFile();
  fd.o = o;
  fd.o.data = new Uint8Array(initialSize);
  fd.allocSize = initialSize;
  fd.totalSize = 0;
  fd.readOnly = false;
  fd.pos = 0;
  return fd;
}
function readExisting$2(o) {
  const fd = new MemFile();
  fd.o = o;
  fd.allocSize = o.data.byteLength;
  fd.totalSize = o.data.byteLength;
  fd.readOnly = true;
  fd.pos = 0;
  return fd;
}
var tmpBuff32$1 = new Uint8Array(4);
var tmpBuff32v$1 = new DataView(tmpBuff32$1.buffer);
var tmpBuff64$1 = new Uint8Array(8);
var tmpBuff64v$1 = new DataView(tmpBuff64$1.buffer);
var MemFile = class {
  constructor() {
    this.pageSize = 1 << 14;
  }
  _resizeIfNeeded(newLen) {
    if (newLen > this.allocSize) {
      const newAllocSize = Math.max(
        this.allocSize + (1 << 20),
        Math.floor(this.allocSize * 1.1),
        newLen
      );
      const newData = new Uint8Array(newAllocSize);
      newData.set(this.o.data);
      this.o.data = newData;
      this.allocSize = newAllocSize;
    }
  }
  async write(buff, pos) {
    const self2 = this;
    if (typeof pos == "undefined") pos = self2.pos;
    if (this.readOnly) throw new Error("Writing a read only file");
    this._resizeIfNeeded(pos + buff.byteLength);
    this.o.data.set(buff.slice(), pos);
    if (pos + buff.byteLength > this.totalSize) this.totalSize = pos + buff.byteLength;
    this.pos = pos + buff.byteLength;
  }
  async readToBuffer(buffDest, offset, len, pos) {
    const self2 = this;
    if (typeof pos == "undefined") pos = self2.pos;
    if (this.readOnly) {
      if (pos + len > this.totalSize) throw new Error("Reading out of bounds");
    }
    this._resizeIfNeeded(pos + len);
    const buffSrc = new Uint8Array(this.o.data.buffer, this.o.data.byteOffset + pos, len);
    buffDest.set(buffSrc, offset);
    this.pos = pos + len;
  }
  async read(len, pos) {
    const self2 = this;
    const buff = new Uint8Array(len);
    await self2.readToBuffer(buff, 0, len, pos);
    return buff;
  }
  close() {
    if (this.o.data.byteLength != this.totalSize) {
      this.o.data = this.o.data.slice(0, this.totalSize);
    }
  }
  async discard() {
  }
  async writeULE32(v, pos) {
    const self2 = this;
    tmpBuff32v$1.setUint32(0, v, true);
    await self2.write(tmpBuff32$1, pos);
  }
  async writeUBE32(v, pos) {
    const self2 = this;
    tmpBuff32v$1.setUint32(0, v, false);
    await self2.write(tmpBuff32$1, pos);
  }
  async writeULE64(v, pos) {
    const self2 = this;
    tmpBuff64v$1.setUint32(0, v & 4294967295, true);
    tmpBuff64v$1.setUint32(4, Math.floor(v / 4294967296), true);
    await self2.write(tmpBuff64$1, pos);
  }
  async readULE32(pos) {
    const self2 = this;
    const b = await self2.read(4, pos);
    const view = new Uint32Array(b.buffer);
    return view[0];
  }
  async readUBE32(pos) {
    const self2 = this;
    const b = await self2.read(4, pos);
    const view = new DataView(b.buffer);
    return view.getUint32(0, false);
  }
  async readULE64(pos) {
    const self2 = this;
    const b = await self2.read(8, pos);
    const view = new Uint32Array(b.buffer);
    return view[1] * 4294967296 + view[0];
  }
  async readString(pos) {
    const self2 = this;
    let currentPosition = typeof pos == "undefined" ? self2.pos : pos;
    if (currentPosition > this.totalSize) {
      if (this.readOnly) {
        throw new Error("Reading out of bounds");
      }
      this._resizeIfNeeded(pos);
    }
    const dataArray = new Uint8Array(
      self2.o.data.buffer,
      currentPosition,
      this.totalSize - currentPosition
    );
    let indexEndOfString = dataArray.findIndex((element) => element === 0);
    let endOfStringFound = indexEndOfString !== -1;
    let str = "";
    if (endOfStringFound) {
      str = new TextDecoder().decode(dataArray.slice(0, indexEndOfString));
      self2.pos = currentPosition + indexEndOfString + 1;
    } else {
      self2.pos = currentPosition;
    }
    return str;
  }
};
var PAGE_SIZE2 = 1 << 22;
function createNew(o) {
  const initialSize = o.initialSize || 0;
  const fd = new BigMemFile();
  fd.o = o;
  const nPages = initialSize ? Math.floor((initialSize - 1) / PAGE_SIZE2) + 1 : 0;
  fd.o.data = [];
  for (let i = 0; i < nPages - 1; i++) {
    fd.o.data.push(new Uint8Array(PAGE_SIZE2));
  }
  if (nPages) fd.o.data.push(new Uint8Array(initialSize - PAGE_SIZE2 * (nPages - 1)));
  fd.totalSize = 0;
  fd.readOnly = false;
  fd.pos = 0;
  return fd;
}
function readExisting$1(o) {
  const fd = new BigMemFile();
  fd.o = o;
  fd.totalSize = (o.data.length - 1) * PAGE_SIZE2 + o.data[o.data.length - 1].byteLength;
  fd.readOnly = true;
  fd.pos = 0;
  return fd;
}
var tmpBuff32 = new Uint8Array(4);
var tmpBuff32v = new DataView(tmpBuff32.buffer);
var tmpBuff64 = new Uint8Array(8);
var tmpBuff64v = new DataView(tmpBuff64.buffer);
var BigMemFile = class {
  constructor() {
    this.pageSize = 1 << 14;
  }
  _resizeIfNeeded(newLen) {
    if (newLen <= this.totalSize) return;
    if (this.readOnly) throw new Error("Reading out of file bounds");
    const nPages = Math.floor((newLen - 1) / PAGE_SIZE2) + 1;
    for (let i = Math.max(this.o.data.length - 1, 0); i < nPages; i++) {
      const newSize = i < nPages - 1 ? PAGE_SIZE2 : newLen - (nPages - 1) * PAGE_SIZE2;
      const p = new Uint8Array(newSize);
      if (i == this.o.data.length - 1) p.set(this.o.data[i]);
      this.o.data[i] = p;
    }
    this.totalSize = newLen;
  }
  async write(buff, pos) {
    const self2 = this;
    if (typeof pos == "undefined") pos = self2.pos;
    if (this.readOnly) throw new Error("Writing a read only file");
    this._resizeIfNeeded(pos + buff.byteLength);
    const firstPage = Math.floor(pos / PAGE_SIZE2);
    let p = firstPage;
    let o = pos % PAGE_SIZE2;
    let r = buff.byteLength;
    while (r > 0) {
      const l = o + r > PAGE_SIZE2 ? PAGE_SIZE2 - o : r;
      const srcView = buff.slice(buff.byteLength - r, buff.byteLength - r + l);
      const dstView = new Uint8Array(self2.o.data[p].buffer, o, l);
      dstView.set(srcView);
      r = r - l;
      p++;
      o = 0;
    }
    this.pos = pos + buff.byteLength;
  }
  async readToBuffer(buffDst, offset, len, pos) {
    const self2 = this;
    if (typeof pos == "undefined") pos = self2.pos;
    if (this.readOnly) {
      if (pos + len > this.totalSize) throw new Error("Reading out of bounds");
    }
    this._resizeIfNeeded(pos + len);
    const firstPage = Math.floor(pos / PAGE_SIZE2);
    let p = firstPage;
    let o = pos % PAGE_SIZE2;
    let r = len;
    while (r > 0) {
      const l = o + r > PAGE_SIZE2 ? PAGE_SIZE2 - o : r;
      const srcView = new Uint8Array(self2.o.data[p].buffer, o, l);
      buffDst.set(srcView, offset + len - r);
      r = r - l;
      p++;
      o = 0;
    }
    this.pos = pos + len;
  }
  async read(len, pos) {
    const self2 = this;
    const buff = new Uint8Array(len);
    await self2.readToBuffer(buff, 0, len, pos);
    return buff;
  }
  close() {
  }
  async discard() {
  }
  async writeULE32(v, pos) {
    const self2 = this;
    tmpBuff32v.setUint32(0, v, true);
    await self2.write(tmpBuff32, pos);
  }
  async writeUBE32(v, pos) {
    const self2 = this;
    tmpBuff32v.setUint32(0, v, false);
    await self2.write(tmpBuff32, pos);
  }
  async writeULE64(v, pos) {
    const self2 = this;
    tmpBuff64v.setUint32(0, v & 4294967295, true);
    tmpBuff64v.setUint32(4, Math.floor(v / 4294967296), true);
    await self2.write(tmpBuff64, pos);
  }
  async readULE32(pos) {
    const self2 = this;
    const b = await self2.read(4, pos);
    const view = new Uint32Array(b.buffer);
    return view[0];
  }
  async readUBE32(pos) {
    const self2 = this;
    const b = await self2.read(4, pos);
    const view = new DataView(b.buffer);
    return view.getUint32(0, false);
  }
  async readULE64(pos) {
    const self2 = this;
    const b = await self2.read(8, pos);
    const view = new Uint32Array(b.buffer);
    return view[1] * 4294967296 + view[0];
  }
  async readString(pos) {
    const self2 = this;
    const fixedSize = 2048;
    let currentPosition = typeof pos == "undefined" ? self2.pos : pos;
    if (currentPosition > this.totalSize) {
      if (this.readOnly) {
        throw new Error("Reading out of bounds");
      }
      this._resizeIfNeeded(pos);
    }
    let endOfStringFound = false;
    let str = "";
    while (!endOfStringFound) {
      let currentPage = Math.floor(currentPosition / PAGE_SIZE2);
      let offsetOnPage = currentPosition % PAGE_SIZE2;
      if (self2.o.data[currentPage] === void 0) {
        throw new Error("ERROR");
      }
      let readLength = Math.min(fixedSize, self2.o.data[currentPage].length - offsetOnPage);
      const dataArray = new Uint8Array(self2.o.data[currentPage].buffer, offsetOnPage, readLength);
      let indexEndOfString = dataArray.findIndex((element) => element === 0);
      endOfStringFound = indexEndOfString !== -1;
      if (endOfStringFound) {
        str += new TextDecoder().decode(dataArray.slice(0, indexEndOfString));
        self2.pos = currentPage * PAGE_SIZE2 + offsetOnPage + indexEndOfString + 1;
      } else {
        str += new TextDecoder().decode(dataArray);
        self2.pos = currentPage * PAGE_SIZE2 + offsetOnPage + dataArray.length;
      }
      currentPosition = self2.pos;
    }
    return str;
  }
};
var O_TRUNC = 1024;
var O_CREAT = 512;
var O_RDWR = 2;
var O_RDONLY = 0;
var DEFAULT_CACHE_SIZE = 1 << 16;
var DEFAULT_PAGE_SIZE = 1 << 13;
async function createOverride(o, b, c) {
  if (typeof o === "string") {
    o = {
      type: "file",
      fileName: o,
      cacheSize: b || DEFAULT_CACHE_SIZE,
      pageSize: c || DEFAULT_PAGE_SIZE
    };
  }
  if (o.type == "file") {
    return await open(o.fileName, O_TRUNC | O_CREAT | O_RDWR, o.cacheSize, o.pageSize);
  } else if (o.type == "mem") {
    return createNew$1(o);
  } else if (o.type == "bigMem") {
    return createNew(o);
  } else {
    throw new Error("Invalid FastFile type: " + o.type);
  }
}
async function readExisting(o, b, c) {
  if (o instanceof Uint8Array) {
    o = {
      type: "mem",
      data: o
    };
  }
  {
    if (typeof o === "string") {
      const buff = await fetch(o).then(function(res) {
        return res.arrayBuffer();
      }).then(function(ab) {
        return new Uint8Array(ab);
      });
      o = {
        type: "mem",
        data: buff
      };
    }
  }
  if (o.type == "file") {
    return await open(o.fileName, O_RDONLY, o.cacheSize, o.pageSize);
  } else if (o.type == "mem") {
    return await readExisting$2(o);
  } else if (o.type == "bigMem") {
    return await readExisting$1(o);
  } else {
    throw new Error("Invalid FastFile type: " + o.type);
  }
}
async function readBinFile(fileName, type, maxVersion, cacheSize, pageSize) {
  const fd = await readExisting(fileName);
  const b = await fd.read(4);
  let readedType = "";
  for (let i = 0; i < 4; i++) readedType += String.fromCharCode(b[i]);
  if (readedType != type) throw new Error(fileName + ": Invalid File format");
  let v = await fd.readULE32();
  if (v > maxVersion) throw new Error("Version not supported");
  const nSections = await fd.readULE32();
  let sections = [];
  for (let i = 0; i < nSections; i++) {
    let ht = await fd.readULE32();
    let hl = await fd.readULE64();
    if (typeof sections[ht] == "undefined") sections[ht] = [];
    sections[ht].push({
      p: fd.pos,
      size: hl
    });
    fd.pos += hl;
  }
  return { fd, sections };
}
async function createBinFile(fileName, type, version, nSections, cacheSize, pageSize) {
  const fd = await createOverride(fileName, cacheSize, pageSize);
  const buff = new Uint8Array(4);
  for (let i = 0; i < 4; i++) buff[i] = type.charCodeAt(i);
  await fd.write(buff, 0);
  await fd.writeULE32(version);
  await fd.writeULE32(nSections);
  return fd;
}
async function startWriteSection(fd, idSection) {
  if (typeof fd.writingSection !== "undefined") throw new Error("Already writing a section");
  await fd.writeULE32(idSection);
  fd.writingSection = {
    pSectionSize: fd.pos
  };
  await fd.writeULE64(0);
}
async function endWriteSection(fd) {
  if (typeof fd.writingSection === "undefined") throw new Error("Not writing a section");
  const sectionSize = fd.pos - fd.writingSection.pSectionSize - 8;
  const oldPos = fd.pos;
  fd.pos = fd.writingSection.pSectionSize;
  await fd.writeULE64(sectionSize);
  fd.pos = oldPos;
  delete fd.writingSection;
}
async function startReadUniqueSection(fd, sections, idSection) {
  if (typeof fd.readingSection !== "undefined") throw new Error("Already reading a section");
  if (!sections[idSection]) throw new Error(fd.fileName + ": Missing section " + idSection);
  if (sections[idSection].length > 1) throw new Error(fd.fileName + ": Section Duplicated " + idSection);
  fd.pos = sections[idSection][0].p;
  fd.readingSection = sections[idSection][0];
}
async function endReadSection(fd, noCheck) {
  if (typeof fd.readingSection === "undefined") throw new Error("Not reading a section");
  if (!noCheck) {
    if (fd.pos - fd.readingSection.p != fd.readingSection.size) throw new Error("Invalid section size reading");
  }
  delete fd.readingSection;
}
async function writeBigInt(fd, n, n8, pos) {
  const buff = new Uint8Array(n8);
  Scalar.toRprLE(buff, 0, n, n8);
  await fd.write(buff, pos);
}
async function readBigInt(fd, n8, pos) {
  const buff = await fd.read(n8, pos);
  return Scalar.fromRprLE(buff, 0, n8);
}
async function readSection(fd, sections, idSection, offset, length) {
  offset = typeof offset === "undefined" ? 0 : offset;
  length = typeof length === "undefined" ? sections[idSection][0].size - offset : length;
  if (offset + length > sections[idSection][0].size) {
    throw new Error("Reading out of the range of the section");
  }
  let buff;
  if (length < 1 << 30) {
    buff = new Uint8Array(length);
  } else {
    buff = new BigBuffer(length);
  }
  await fd.readToBuffer(buff, 0, length, sections[idSection][0].p + offset);
  return buff;
}
var bls12381r$1 = Scalar.e("73eda753299d7d483339d80809a1d80553bda402fffe5bfeffffffff00000001", 16);
var bn128r$1 = Scalar.e("21888242871839275222246405745257275088548364400416034343698204186575808495617");
var bls12381q2 = Scalar.e("1a0111ea397fe69a4b1ba7b6434bacd764774b84f38512bf6730d2a0f6b0f6241eabfffeb153ffffb9feffffffffaaab", 16);
var bn128q2 = Scalar.e("21888242871839275222246405745257275088696311157297823662689037894645226208583");
async function getCurveFromQ(q) {
  let curve2;
  if (Scalar.eq(q, bn128q2)) {
    curve2 = await buildBn128();
  } else if (Scalar.eq(q, bls12381q2)) {
    curve2 = await buildBls12381();
  } else {
    throw new Error(`Curve not supported: ${Scalar.toString(q)}`);
  }
  return curve2;
}
async function getCurveFromName(name) {
  let curve2;
  const normName = normalizeName(name);
  if (["BN128", "BN254", "ALTBN128"].indexOf(normName) >= 0) {
    curve2 = await buildBn128();
  } else if (["BLS12381"].indexOf(normName) >= 0) {
    curve2 = await buildBls12381();
  } else {
    throw new Error(`Curve not supported: ${name}`);
  }
  return curve2;
  function normalizeName(n) {
    return n.toUpperCase().match(/[A-Za-z0-9]+/g).join("");
  }
}
var commonjsGlobal = typeof globalThis !== "undefined" ? globalThis : typeof window !== "undefined" ? window : typeof global !== "undefined" ? global : typeof self !== "undefined" ? self : {};
var blake2bWasm = { exports: {} };
var nanoassert = assert$1;
var AssertionError = class extends Error {
};
AssertionError.prototype.name = "AssertionError";
function assert$1(t, m) {
  if (!t) {
    var err = new AssertionError(m);
    if (Error.captureStackTrace) Error.captureStackTrace(err, assert$1);
    throw err;
  }
}
var browser = { exports: {} };
function byteLength$4(string2) {
  return string2.length;
}
function toString$4(buffer) {
  const len = buffer.byteLength;
  let result = "";
  for (let i = 0; i < len; i++) {
    result += String.fromCharCode(buffer[i]);
  }
  return result;
}
function write$5(buffer, string2, offset = 0, length = byteLength$4(string2)) {
  const len = Math.min(length, buffer.byteLength - offset);
  for (let i = 0; i < len; i++) {
    buffer[offset + i] = string2.charCodeAt(i);
  }
  return len;
}
var ascii = {
  byteLength: byteLength$4,
  toString: toString$4,
  write: write$5
};
var alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
var codes = new Uint8Array(256);
for (let i = 0; i < alphabet.length; i++) {
  codes[alphabet.charCodeAt(i)] = i;
}
codes[
  /* - */
  45
] = 62;
codes[
  /* _ */
  95
] = 63;
function byteLength$3(string2) {
  let len = string2.length;
  if (string2.charCodeAt(len - 1) === 61) len--;
  if (len > 1 && string2.charCodeAt(len - 1) === 61) len--;
  return len * 3 >>> 2;
}
function toString$3(buffer) {
  const len = buffer.byteLength;
  let result = "";
  for (let i = 0; i < len; i += 3) {
    result += alphabet[buffer[i] >> 2] + alphabet[(buffer[i] & 3) << 4 | buffer[i + 1] >> 4] + alphabet[(buffer[i + 1] & 15) << 2 | buffer[i + 2] >> 6] + alphabet[buffer[i + 2] & 63];
  }
  if (len % 3 === 2) {
    result = result.substring(0, result.length - 1) + "=";
  } else if (len % 3 === 1) {
    result = result.substring(0, result.length - 2) + "==";
  }
  return result;
}
function write$4(buffer, string2, offset = 0, length = byteLength$3(string2)) {
  const len = Math.min(length, buffer.byteLength - offset);
  for (let i = 0, j = 0; j < len; i += 4) {
    const a = codes[string2.charCodeAt(i)];
    const b = codes[string2.charCodeAt(i + 1)];
    const c = codes[string2.charCodeAt(i + 2)];
    const d = codes[string2.charCodeAt(i + 3)];
    buffer[j++] = a << 2 | b >> 4;
    buffer[j++] = (b & 15) << 4 | c >> 2;
    buffer[j++] = (c & 3) << 6 | d & 63;
  }
  return len;
}
var base64 = {
  byteLength: byteLength$3,
  toString: toString$3,
  write: write$4
};
function byteLength$2(string2) {
  return string2.length >>> 1;
}
function toString$2(buffer) {
  const len = buffer.byteLength;
  buffer = new DataView(buffer.buffer, buffer.byteOffset, len);
  let result = "";
  let i = 0;
  for (let n = len - len % 4; i < n; i += 4) {
    result += buffer.getUint32(i).toString(16).padStart(8, "0");
  }
  for (; i < len; i++) {
    result += buffer.getUint8(i).toString(16).padStart(2, "0");
  }
  return result;
}
function write$3(buffer, string2, offset = 0, length = byteLength$2(string2)) {
  const len = Math.min(length, buffer.byteLength - offset);
  for (let i = 0; i < len; i++) {
    const a = hexValue(string2.charCodeAt(i * 2));
    const b = hexValue(string2.charCodeAt(i * 2 + 1));
    if (a === void 0 || b === void 0) {
      return buffer.subarray(0, i);
    }
    buffer[offset + i] = a << 4 | b;
  }
  return len;
}
var hex = {
  byteLength: byteLength$2,
  toString: toString$2,
  write: write$3
};
function hexValue(char) {
  if (char >= 48 && char <= 57) return char - 48;
  if (char >= 65 && char <= 70) return char - 65 + 10;
  if (char >= 97 && char <= 102) return char - 97 + 10;
}
function byteLength$1(string2) {
  let length = 0;
  for (let i = 0, n = string2.length; i < n; i++) {
    const code = string2.charCodeAt(i);
    if (code >= 55296 && code <= 56319 && i + 1 < n) {
      const code2 = string2.charCodeAt(i + 1);
      if (code2 >= 56320 && code2 <= 57343) {
        length += 4;
        i++;
        continue;
      }
    }
    if (code <= 127) length += 1;
    else if (code <= 2047) length += 2;
    else length += 3;
  }
  return length;
}
var toString$1;
if (typeof TextDecoder !== "undefined") {
  const decoder = new TextDecoder();
  toString$1 = function toString3(buffer) {
    return decoder.decode(buffer);
  };
} else {
  toString$1 = function toString3(buffer) {
    const len = buffer.byteLength;
    let output = "";
    let i = 0;
    while (i < len) {
      let byte = buffer[i];
      if (byte <= 127) {
        output += String.fromCharCode(byte);
        i++;
        continue;
      }
      let bytesNeeded = 0;
      let codePoint = 0;
      if (byte <= 223) {
        bytesNeeded = 1;
        codePoint = byte & 31;
      } else if (byte <= 239) {
        bytesNeeded = 2;
        codePoint = byte & 15;
      } else if (byte <= 244) {
        bytesNeeded = 3;
        codePoint = byte & 7;
      }
      if (len - i - bytesNeeded > 0) {
        let k = 0;
        while (k < bytesNeeded) {
          byte = buffer[i + k + 1];
          codePoint = codePoint << 6 | byte & 63;
          k += 1;
        }
      } else {
        codePoint = 65533;
        bytesNeeded = len - i;
      }
      output += String.fromCodePoint(codePoint);
      i += bytesNeeded + 1;
    }
    return output;
  };
}
var write$2;
if (typeof TextEncoder !== "undefined") {
  const encoder = new TextEncoder();
  write$2 = function write(buffer, string2, offset = 0, length = byteLength$1(string2)) {
    const len = Math.min(length, buffer.byteLength - offset);
    encoder.encodeInto(string2, buffer.subarray(offset, offset + len));
    return len;
  };
} else {
  write$2 = function write(buffer, string2, offset = 0, length = byteLength$1(string2)) {
    const len = Math.min(length, buffer.byteLength - offset);
    buffer = buffer.subarray(offset, offset + len);
    let i = 0;
    let j = 0;
    while (i < string2.length) {
      const code = string2.codePointAt(i);
      if (code <= 127) {
        buffer[j++] = code;
        i++;
        continue;
      }
      let count = 0;
      let bits2 = 0;
      if (code <= 2047) {
        count = 6;
        bits2 = 192;
      } else if (code <= 65535) {
        count = 12;
        bits2 = 224;
      } else if (code <= 2097151) {
        count = 18;
        bits2 = 240;
      }
      buffer[j++] = bits2 | code >> count;
      count -= 6;
      while (count >= 0) {
        buffer[j++] = 128 | code >> count & 63;
        count -= 6;
      }
      i += code >= 65536 ? 2 : 1;
    }
    return len;
  };
}
var utf8 = {
  byteLength: byteLength$1,
  toString: toString$1,
  write: write$2
};
function byteLength(string2) {
  return string2.length * 2;
}
function toString2(buffer) {
  const len = buffer.byteLength;
  let result = "";
  for (let i = 0; i < len - 1; i += 2) {
    result += String.fromCharCode(buffer[i] + buffer[i + 1] * 256);
  }
  return result;
}
function write$1(buffer, string2, offset = 0, length = byteLength(string2)) {
  const len = Math.min(length, buffer.byteLength - offset);
  let units = len;
  for (let i = 0; i < string2.length; ++i) {
    if ((units -= 2) < 0) break;
    const c = string2.charCodeAt(i);
    const hi = c >> 8;
    const lo = c % 256;
    buffer[offset + i * 2] = lo;
    buffer[offset + i * 2 + 1] = hi;
  }
  return len;
}
var utf16le = {
  byteLength,
  toString: toString2,
  write: write$1
};
(function(module, exports) {
  const ascii$1 = ascii;
  const base64$1 = base64;
  const hex$1 = hex;
  const utf8$1 = utf8;
  const utf16le$1 = utf16le;
  const LE = new Uint8Array(Uint16Array.of(255).buffer)[0] === 255;
  function codecFor(encoding) {
    switch (encoding) {
      case "ascii":
        return ascii$1;
      case "base64":
        return base64$1;
      case "hex":
        return hex$1;
      case "utf8":
      case "utf-8":
      case void 0:
        return utf8$1;
      case "ucs2":
      case "ucs-2":
      case "utf16le":
      case "utf-16le":
        return utf16le$1;
      default:
        throw new Error(`Unknown encoding: ${encoding}`);
    }
  }
  function isBuffer(value) {
    return value instanceof Uint8Array;
  }
  function isEncoding(encoding) {
    try {
      codecFor(encoding);
      return true;
    } catch {
      return false;
    }
  }
  function alloc(size, fill2, encoding) {
    const buffer = new Uint8Array(size);
    if (fill2 !== void 0) exports.fill(buffer, fill2, 0, buffer.byteLength, encoding);
    return buffer;
  }
  function allocUnsafe(size) {
    return new Uint8Array(size);
  }
  function allocUnsafeSlow(size) {
    return new Uint8Array(size);
  }
  function byteLength2(string2, encoding) {
    return codecFor(encoding).byteLength(string2);
  }
  function compare2(a, b) {
    if (a === b) return 0;
    const len = Math.min(a.byteLength, b.byteLength);
    a = new DataView(a.buffer, a.byteOffset, a.byteLength);
    b = new DataView(b.buffer, b.byteOffset, b.byteLength);
    let i = 0;
    for (let n = len - len % 4; i < n; i += 4) {
      const x = a.getUint32(i, LE);
      const y = b.getUint32(i, LE);
      if (x !== y) break;
    }
    for (; i < len; i++) {
      const x = a.getUint8(i);
      const y = b.getUint8(i);
      if (x < y) return -1;
      if (x > y) return 1;
    }
    return a.byteLength > b.byteLength ? 1 : a.byteLength < b.byteLength ? -1 : 0;
  }
  function concat(buffers, totalLength) {
    if (totalLength === void 0) {
      totalLength = buffers.reduce((len, buffer) => len + buffer.byteLength, 0);
    }
    const result = new Uint8Array(totalLength);
    let offset = 0;
    for (const buffer of buffers) {
      if (offset + buffer.byteLength > result.byteLength) {
        const sub2 = buffer.subarray(0, result.byteLength - offset);
        result.set(sub2, offset);
        return result;
      }
      result.set(buffer, offset);
      offset += buffer.byteLength;
    }
    return result;
  }
  function copy(source, target, targetStart = 0, start = 0, end = source.byteLength) {
    if (end > 0 && end < start) return 0;
    if (end === start) return 0;
    if (source.byteLength === 0 || target.byteLength === 0) return 0;
    if (targetStart < 0) throw new RangeError("targetStart is out of range");
    if (start < 0 || start >= source.byteLength) throw new RangeError("sourceStart is out of range");
    if (end < 0) throw new RangeError("sourceEnd is out of range");
    if (targetStart >= target.byteLength) targetStart = target.byteLength;
    if (end > source.byteLength) end = source.byteLength;
    if (target.byteLength - targetStart < end - start) {
      end = target.length - targetStart + start;
    }
    const len = end - start;
    if (source === target) {
      target.copyWithin(targetStart, start, end);
    } else {
      target.set(source.subarray(start, end), targetStart);
    }
    return len;
  }
  function equals(a, b) {
    if (a === b) return true;
    if (a.byteLength !== b.byteLength) return false;
    const len = a.byteLength;
    a = new DataView(a.buffer, a.byteOffset, a.byteLength);
    b = new DataView(b.buffer, b.byteOffset, b.byteLength);
    let i = 0;
    for (let n = len - len % 4; i < n; i += 4) {
      if (a.getUint32(i, LE) !== b.getUint32(i, LE)) return false;
    }
    for (; i < len; i++) {
      if (a.getUint8(i) !== b.getUint8(i)) return false;
    }
    return true;
  }
  function fill(buffer, value, offset, end, encoding) {
    if (typeof value === "string") {
      if (typeof offset === "string") {
        encoding = offset;
        offset = 0;
        end = buffer.byteLength;
      } else if (typeof end === "string") {
        encoding = end;
        end = buffer.byteLength;
      }
    } else if (typeof value === "number") {
      value = value & 255;
    } else if (typeof value === "boolean") {
      value = +value;
    }
    if (offset < 0 || buffer.byteLength < offset || buffer.byteLength < end) {
      throw new RangeError("Out of range index");
    }
    if (offset === void 0) offset = 0;
    if (end === void 0) end = buffer.byteLength;
    if (end <= offset) return buffer;
    if (!value) value = 0;
    if (typeof value === "number") {
      for (let i = offset; i < end; ++i) {
        buffer[i] = value;
      }
    } else {
      value = isBuffer(value) ? value : from(value, encoding);
      const len = value.byteLength;
      for (let i = 0; i < end - offset; ++i) {
        buffer[i + offset] = value[i % len];
      }
    }
    return buffer;
  }
  function from(value, encodingOrOffset, length) {
    if (typeof value === "string") return fromString2(value, encodingOrOffset);
    if (Array.isArray(value)) return fromArray2(value);
    if (ArrayBuffer.isView(value)) return fromBuffer(value);
    return fromArrayBuffer(value, encodingOrOffset, length);
  }
  function fromString2(string2, encoding) {
    const codec = codecFor(encoding);
    const buffer = new Uint8Array(codec.byteLength(string2));
    codec.write(buffer, string2, 0, buffer.byteLength);
    return buffer;
  }
  function fromArray2(array) {
    const buffer = new Uint8Array(array.length);
    buffer.set(array);
    return buffer;
  }
  function fromBuffer(buffer) {
    const copy2 = new Uint8Array(buffer.byteLength);
    copy2.set(buffer);
    return copy2;
  }
  function fromArrayBuffer(arrayBuffer, byteOffset, length) {
    return new Uint8Array(arrayBuffer, byteOffset, length);
  }
  function includes(buffer, value, byteOffset, encoding) {
    return indexOf(buffer, value, byteOffset, encoding) !== -1;
  }
  function bidirectionalIndexOf(buffer, value, byteOffset, encoding, first) {
    if (buffer.byteLength === 0) return -1;
    if (typeof byteOffset === "string") {
      encoding = byteOffset;
      byteOffset = 0;
    } else if (byteOffset === void 0) {
      byteOffset = first ? 0 : buffer.length - 1;
    } else if (byteOffset < 0) {
      byteOffset += buffer.byteLength;
    }
    if (byteOffset >= buffer.byteLength) {
      if (first) return -1;
      else byteOffset = buffer.byteLength - 1;
    } else if (byteOffset < 0) {
      if (first) byteOffset = 0;
      else return -1;
    }
    if (typeof value === "string") {
      value = from(value, encoding);
    } else if (typeof value === "number") {
      value = value & 255;
      if (first) {
        return buffer.indexOf(value, byteOffset);
      } else {
        return buffer.lastIndexOf(value, byteOffset);
      }
    }
    if (value.byteLength === 0) return -1;
    if (first) {
      let foundIndex = -1;
      for (let i = byteOffset; i < buffer.byteLength; i++) {
        if (buffer[i] === value[foundIndex === -1 ? 0 : i - foundIndex]) {
          if (foundIndex === -1) foundIndex = i;
          if (i - foundIndex + 1 === value.byteLength) return foundIndex;
        } else {
          if (foundIndex !== -1) i -= i - foundIndex;
          foundIndex = -1;
        }
      }
    } else {
      if (byteOffset + value.byteLength > buffer.byteLength) {
        byteOffset = buffer.byteLength - value.byteLength;
      }
      for (let i = byteOffset; i >= 0; i--) {
        let found = true;
        for (let j = 0; j < value.byteLength; j++) {
          if (buffer[i + j] !== value[j]) {
            found = false;
            break;
          }
        }
        if (found) return i;
      }
    }
    return -1;
  }
  function indexOf(buffer, value, byteOffset, encoding) {
    return bidirectionalIndexOf(
      buffer,
      value,
      byteOffset,
      encoding,
      true
      /* first */
    );
  }
  function lastIndexOf(buffer, value, byteOffset, encoding) {
    return bidirectionalIndexOf(
      buffer,
      value,
      byteOffset,
      encoding,
      false
      /* last */
    );
  }
  function swap(buffer, n, m) {
    const i = buffer[n];
    buffer[n] = buffer[m];
    buffer[m] = i;
  }
  function swap16(buffer) {
    const len = buffer.byteLength;
    if (len % 2 !== 0) throw new RangeError("Buffer size must be a multiple of 16-bits");
    for (let i = 0; i < len; i += 2) swap(buffer, i, i + 1);
    return buffer;
  }
  function swap32(buffer) {
    const len = buffer.byteLength;
    if (len % 4 !== 0) throw new RangeError("Buffer size must be a multiple of 32-bits");
    for (let i = 0; i < len; i += 4) {
      swap(buffer, i, i + 3);
      swap(buffer, i + 1, i + 2);
    }
    return buffer;
  }
  function swap64(buffer) {
    const len = buffer.byteLength;
    if (len % 8 !== 0) throw new RangeError("Buffer size must be a multiple of 64-bits");
    for (let i = 0; i < len; i += 8) {
      swap(buffer, i, i + 7);
      swap(buffer, i + 1, i + 6);
      swap(buffer, i + 2, i + 5);
      swap(buffer, i + 3, i + 4);
    }
    return buffer;
  }
  function toBuffer(buffer) {
    return buffer;
  }
  function toString3(buffer, encoding, start = 0, end = buffer.byteLength) {
    const len = buffer.byteLength;
    if (start >= len) return "";
    if (end <= start) return "";
    if (start < 0) start = 0;
    if (end > len) end = len;
    if (start !== 0 || end < len) buffer = buffer.subarray(start, end);
    return codecFor(encoding).toString(buffer);
  }
  function write(buffer, string2, offset, length, encoding) {
    if (offset === void 0) {
      encoding = "utf8";
    } else if (length === void 0 && typeof offset === "string") {
      encoding = offset;
      offset = void 0;
    } else if (encoding === void 0 && typeof length === "string") {
      encoding = length;
      length = void 0;
    }
    return codecFor(encoding).write(buffer, string2, offset, length);
  }
  function writeDoubleLE(buffer, value, offset) {
    if (offset === void 0) offset = 0;
    const view = new DataView(buffer.buffer, buffer.byteOffset, buffer.byteLength);
    view.setFloat64(offset, value, true);
    return offset + 8;
  }
  function writeFloatLE(buffer, value, offset) {
    if (offset === void 0) offset = 0;
    const view = new DataView(buffer.buffer, buffer.byteOffset, buffer.byteLength);
    view.setFloat32(offset, value, true);
    return offset + 4;
  }
  function writeUInt32LE(buffer, value, offset) {
    if (offset === void 0) offset = 0;
    const view = new DataView(buffer.buffer, buffer.byteOffset, buffer.byteLength);
    view.setUint32(offset, value, true);
    return offset + 4;
  }
  function writeInt32LE(buffer, value, offset) {
    if (offset === void 0) offset = 0;
    const view = new DataView(buffer.buffer, buffer.byteOffset, buffer.byteLength);
    view.setInt32(offset, value, true);
    return offset + 4;
  }
  function readDoubleLE(buffer, offset) {
    if (offset === void 0) offset = 0;
    const view = new DataView(buffer.buffer, buffer.byteOffset, buffer.byteLength);
    return view.getFloat64(offset, true);
  }
  function readFloatLE(buffer, offset) {
    if (offset === void 0) offset = 0;
    const view = new DataView(buffer.buffer, buffer.byteOffset, buffer.byteLength);
    return view.getFloat32(offset, true);
  }
  function readUInt32LE(buffer, offset) {
    if (offset === void 0) offset = 0;
    const view = new DataView(buffer.buffer, buffer.byteOffset, buffer.byteLength);
    return view.getUint32(offset, true);
  }
  function readInt32LE(buffer, offset) {
    if (offset === void 0) offset = 0;
    const view = new DataView(buffer.buffer, buffer.byteOffset, buffer.byteLength);
    return view.getInt32(offset, true);
  }
  module.exports = exports = {
    isBuffer,
    isEncoding,
    alloc,
    allocUnsafe,
    allocUnsafeSlow,
    byteLength: byteLength2,
    compare: compare2,
    concat,
    copy,
    equals,
    fill,
    from,
    includes,
    indexOf,
    lastIndexOf,
    swap16,
    swap32,
    swap64,
    toBuffer,
    toString: toString3,
    write,
    writeDoubleLE,
    writeFloatLE,
    writeUInt32LE,
    writeInt32LE,
    readDoubleLE,
    readFloatLE,
    readUInt32LE,
    readInt32LE
  };
})(browser, browser.exports);
var blake2b;
var hasRequiredBlake2b;
function requireBlake2b() {
  if (hasRequiredBlake2b) return blake2b;
  hasRequiredBlake2b = 1;
  var __commonJS = (cb, mod2) => function __require() {
    return mod2 || (0, cb[Object.keys(cb)[0]])((mod2 = { exports: {} }).exports, mod2), mod2.exports;
  };
  var __toBinary = /* @__PURE__ */ (() => {
    var table = new Uint8Array(128);
    for (var i = 0; i < 64; i++)
      table[i < 26 ? i + 65 : i < 52 ? i + 71 : i < 62 ? i - 4 : i * 4 - 205] = i;
    return (base642) => {
      var n = base642.length, bytes2 = new Uint8Array((n - (base642[n - 1] == "=") - (base642[n - 2] == "=")) * 3 / 4 | 0);
      for (var i2 = 0, j = 0; i2 < n; ) {
        var c0 = table[base642.charCodeAt(i2++)], c1 = table[base642.charCodeAt(i2++)];
        var c2 = table[base642.charCodeAt(i2++)], c3 = table[base642.charCodeAt(i2++)];
        bytes2[j++] = c0 << 2 | c1 >> 4;
        bytes2[j++] = c1 << 4 | c2 >> 2;
        bytes2[j++] = c2 << 6 | c3;
      }
      return bytes2;
    };
  })();
  var require_blake2b = __commonJS({
    "wasm-binary:./blake2b.wat"(exports2, module2) {
      module2.exports = __toBinary("AGFzbQEAAAABEANgAn9/AGADf39/AGABfwADBQQAAQICBQUBAQroBwdNBQZtZW1vcnkCAAxibGFrZTJiX2luaXQAAA5ibGFrZTJiX3VwZGF0ZQABDWJsYWtlMmJfZmluYWwAAhBibGFrZTJiX2NvbXByZXNzAAMKvz8EwAIAIABCADcDACAAQgA3AwggAEIANwMQIABCADcDGCAAQgA3AyAgAEIANwMoIABCADcDMCAAQgA3AzggAEIANwNAIABCADcDSCAAQgA3A1AgAEIANwNYIABCADcDYCAAQgA3A2ggAEIANwNwIABCADcDeCAAQoiS853/zPmE6gBBACkDAIU3A4ABIABCu86qptjQ67O7f0EIKQMAhTcDiAEgAEKr8NP0r+68tzxBECkDAIU3A5ABIABC8e30+KWn/aelf0EYKQMAhTcDmAEgAELRhZrv+s+Uh9EAQSApAwCFNwOgASAAQp/Y+dnCkdqCm39BKCkDAIU3A6gBIABC6/qG2r+19sEfQTApAwCFNwOwASAAQvnC+JuRo7Pw2wBBOCkDAIU3A7gBIABCADcDwAEgAEIANwPIASAAQgA3A9ABC20BA38gAEHAAWohAyAAQcgBaiEEIAQpAwCnIQUCQANAIAEgAkYNASAFQYABRgRAIAMgAykDACAFrXw3AwBBACEFIAAQAwsgACAFaiABLQAAOgAAIAVBAWohBSABQQFqIQEMAAsLIAQgBa03AwALYQEDfyAAQcABaiEBIABByAFqIQIgASABKQMAIAIpAwB8NwMAIABCfzcD0AEgAikDAKchAwJAA0AgA0GAAUYNASAAIANqQQA6AAAgA0EBaiEDDAALCyACIAOtNwMAIAAQAwuqOwIgfgl/IABBgAFqISEgAEGIAWohIiAAQZABaiEjIABBmAFqISQgAEGgAWohJSAAQagBaiEmIABBsAFqIScgAEG4AWohKCAhKQMAIQEgIikDACECICMpAwAhAyAkKQMAIQQgJSkDACEFICYpAwAhBiAnKQMAIQcgKCkDACEIQoiS853/zPmE6gAhCUK7zqqm2NDrs7t/IQpCq/DT9K/uvLc8IQtC8e30+KWn/aelfyEMQtGFmu/6z5SH0QAhDUKf2PnZwpHagpt/IQ5C6/qG2r+19sEfIQ9C+cL4m5Gjs/DbACEQIAApAwAhESAAKQMIIRIgACkDECETIAApAxghFCAAKQMgIRUgACkDKCEWIAApAzAhFyAAKQM4IRggACkDQCEZIAApA0ghGiAAKQNQIRsgACkDWCEcIAApA2AhHSAAKQNoIR4gACkDcCEfIAApA3ghICANIAApA8ABhSENIA8gACkD0AGFIQ8gASAFIBF8fCEBIA0gAYVCIIohDSAJIA18IQkgBSAJhUIYiiEFIAEgBSASfHwhASANIAGFQhCKIQ0gCSANfCEJIAUgCYVCP4ohBSACIAYgE3x8IQIgDiAChUIgiiEOIAogDnwhCiAGIAqFQhiKIQYgAiAGIBR8fCECIA4gAoVCEIohDiAKIA58IQogBiAKhUI/iiEGIAMgByAVfHwhAyAPIAOFQiCKIQ8gCyAPfCELIAcgC4VCGIohByADIAcgFnx8IQMgDyADhUIQiiEPIAsgD3whCyAHIAuFQj+KIQcgBCAIIBd8fCEEIBAgBIVCIIohECAMIBB8IQwgCCAMhUIYiiEIIAQgCCAYfHwhBCAQIASFQhCKIRAgDCAQfCEMIAggDIVCP4ohCCABIAYgGXx8IQEgECABhUIgiiEQIAsgEHwhCyAGIAuFQhiKIQYgASAGIBp8fCEBIBAgAYVCEIohECALIBB8IQsgBiALhUI/iiEGIAIgByAbfHwhAiANIAKFQiCKIQ0gDCANfCEMIAcgDIVCGIohByACIAcgHHx8IQIgDSAChUIQiiENIAwgDXwhDCAHIAyFQj+KIQcgAyAIIB18fCEDIA4gA4VCIIohDiAJIA58IQkgCCAJhUIYiiEIIAMgCCAefHwhAyAOIAOFQhCKIQ4gCSAOfCEJIAggCYVCP4ohCCAEIAUgH3x8IQQgDyAEhUIgiiEPIAogD3whCiAFIAqFQhiKIQUgBCAFICB8fCEEIA8gBIVCEIohDyAKIA98IQogBSAKhUI/iiEFIAEgBSAffHwhASANIAGFQiCKIQ0gCSANfCEJIAUgCYVCGIohBSABIAUgG3x8IQEgDSABhUIQiiENIAkgDXwhCSAFIAmFQj+KIQUgAiAGIBV8fCECIA4gAoVCIIohDiAKIA58IQogBiAKhUIYiiEGIAIgBiAZfHwhAiAOIAKFQhCKIQ4gCiAOfCEKIAYgCoVCP4ohBiADIAcgGnx8IQMgDyADhUIgiiEPIAsgD3whCyAHIAuFQhiKIQcgAyAHICB8fCEDIA8gA4VCEIohDyALIA98IQsgByALhUI/iiEHIAQgCCAefHwhBCAQIASFQiCKIRAgDCAQfCEMIAggDIVCGIohCCAEIAggF3x8IQQgECAEhUIQiiEQIAwgEHwhDCAIIAyFQj+KIQggASAGIBJ8fCEBIBAgAYVCIIohECALIBB8IQsgBiALhUIYiiEGIAEgBiAdfHwhASAQIAGFQhCKIRAgCyAQfCELIAYgC4VCP4ohBiACIAcgEXx8IQIgDSAChUIgiiENIAwgDXwhDCAHIAyFQhiKIQcgAiAHIBN8fCECIA0gAoVCEIohDSAMIA18IQwgByAMhUI/iiEHIAMgCCAcfHwhAyAOIAOFQiCKIQ4gCSAOfCEJIAggCYVCGIohCCADIAggGHx8IQMgDiADhUIQiiEOIAkgDnwhCSAIIAmFQj+KIQggBCAFIBZ8fCEEIA8gBIVCIIohDyAKIA98IQogBSAKhUIYiiEFIAQgBSAUfHwhBCAPIASFQhCKIQ8gCiAPfCEKIAUgCoVCP4ohBSABIAUgHHx8IQEgDSABhUIgiiENIAkgDXwhCSAFIAmFQhiKIQUgASAFIBl8fCEBIA0gAYVCEIohDSAJIA18IQkgBSAJhUI/iiEFIAIgBiAdfHwhAiAOIAKFQiCKIQ4gCiAOfCEKIAYgCoVCGIohBiACIAYgEXx8IQIgDiAChUIQiiEOIAogDnwhCiAGIAqFQj+KIQYgAyAHIBZ8fCEDIA8gA4VCIIohDyALIA98IQsgByALhUIYiiEHIAMgByATfHwhAyAPIAOFQhCKIQ8gCyAPfCELIAcgC4VCP4ohByAEIAggIHx8IQQgECAEhUIgiiEQIAwgEHwhDCAIIAyFQhiKIQggBCAIIB58fCEEIBAgBIVCEIohECAMIBB8IQwgCCAMhUI/iiEIIAEgBiAbfHwhASAQIAGFQiCKIRAgCyAQfCELIAYgC4VCGIohBiABIAYgH3x8IQEgECABhUIQiiEQIAsgEHwhCyAGIAuFQj+KIQYgAiAHIBR8fCECIA0gAoVCIIohDSAMIA18IQwgByAMhUIYiiEHIAIgByAXfHwhAiANIAKFQhCKIQ0gDCANfCEMIAcgDIVCP4ohByADIAggGHx8IQMgDiADhUIgiiEOIAkgDnwhCSAIIAmFQhiKIQggAyAIIBJ8fCEDIA4gA4VCEIohDiAJIA58IQkgCCAJhUI/iiEIIAQgBSAafHwhBCAPIASFQiCKIQ8gCiAPfCEKIAUgCoVCGIohBSAEIAUgFXx8IQQgDyAEhUIQiiEPIAogD3whCiAFIAqFQj+KIQUgASAFIBh8fCEBIA0gAYVCIIohDSAJIA18IQkgBSAJhUIYiiEFIAEgBSAafHwhASANIAGFQhCKIQ0gCSANfCEJIAUgCYVCP4ohBSACIAYgFHx8IQIgDiAChUIgiiEOIAogDnwhCiAGIAqFQhiKIQYgAiAGIBJ8fCECIA4gAoVCEIohDiAKIA58IQogBiAKhUI/iiEGIAMgByAefHwhAyAPIAOFQiCKIQ8gCyAPfCELIAcgC4VCGIohByADIAcgHXx8IQMgDyADhUIQiiEPIAsgD3whCyAHIAuFQj+KIQcgBCAIIBx8fCEEIBAgBIVCIIohECAMIBB8IQwgCCAMhUIYiiEIIAQgCCAffHwhBCAQIASFQhCKIRAgDCAQfCEMIAggDIVCP4ohCCABIAYgE3x8IQEgECABhUIgiiEQIAsgEHwhCyAGIAuFQhiKIQYgASAGIBd8fCEBIBAgAYVCEIohECALIBB8IQsgBiALhUI/iiEGIAIgByAWfHwhAiANIAKFQiCKIQ0gDCANfCEMIAcgDIVCGIohByACIAcgG3x8IQIgDSAChUIQiiENIAwgDXwhDCAHIAyFQj+KIQcgAyAIIBV8fCEDIA4gA4VCIIohDiAJIA58IQkgCCAJhUIYiiEIIAMgCCARfHwhAyAOIAOFQhCKIQ4gCSAOfCEJIAggCYVCP4ohCCAEIAUgIHx8IQQgDyAEhUIgiiEPIAogD3whCiAFIAqFQhiKIQUgBCAFIBl8fCEEIA8gBIVCEIohDyAKIA98IQogBSAKhUI/iiEFIAEgBSAafHwhASANIAGFQiCKIQ0gCSANfCEJIAUgCYVCGIohBSABIAUgEXx8IQEgDSABhUIQiiENIAkgDXwhCSAFIAmFQj+KIQUgAiAGIBZ8fCECIA4gAoVCIIohDiAKIA58IQogBiAKhUIYiiEGIAIgBiAYfHwhAiAOIAKFQhCKIQ4gCiAOfCEKIAYgCoVCP4ohBiADIAcgE3x8IQMgDyADhUIgiiEPIAsgD3whCyAHIAuFQhiKIQcgAyAHIBV8fCEDIA8gA4VCEIohDyALIA98IQsgByALhUI/iiEHIAQgCCAbfHwhBCAQIASFQiCKIRAgDCAQfCEMIAggDIVCGIohCCAEIAggIHx8IQQgECAEhUIQiiEQIAwgEHwhDCAIIAyFQj+KIQggASAGIB98fCEBIBAgAYVCIIohECALIBB8IQsgBiALhUIYiiEGIAEgBiASfHwhASAQIAGFQhCKIRAgCyAQfCELIAYgC4VCP4ohBiACIAcgHHx8IQIgDSAChUIgiiENIAwgDXwhDCAHIAyFQhiKIQcgAiAHIB18fCECIA0gAoVCEIohDSAMIA18IQwgByAMhUI/iiEHIAMgCCAXfHwhAyAOIAOFQiCKIQ4gCSAOfCEJIAggCYVCGIohCCADIAggGXx8IQMgDiADhUIQiiEOIAkgDnwhCSAIIAmFQj+KIQggBCAFIBR8fCEEIA8gBIVCIIohDyAKIA98IQogBSAKhUIYiiEFIAQgBSAefHwhBCAPIASFQhCKIQ8gCiAPfCEKIAUgCoVCP4ohBSABIAUgE3x8IQEgDSABhUIgiiENIAkgDXwhCSAFIAmFQhiKIQUgASAFIB18fCEBIA0gAYVCEIohDSAJIA18IQkgBSAJhUI/iiEFIAIgBiAXfHwhAiAOIAKFQiCKIQ4gCiAOfCEKIAYgCoVCGIohBiACIAYgG3x8IQIgDiAChUIQiiEOIAogDnwhCiAGIAqFQj+KIQYgAyAHIBF8fCEDIA8gA4VCIIohDyALIA98IQsgByALhUIYiiEHIAMgByAcfHwhAyAPIAOFQhCKIQ8gCyAPfCELIAcgC4VCP4ohByAEIAggGXx8IQQgECAEhUIgiiEQIAwgEHwhDCAIIAyFQhiKIQggBCAIIBR8fCEEIBAgBIVCEIohECAMIBB8IQwgCCAMhUI/iiEIIAEgBiAVfHwhASAQIAGFQiCKIRAgCyAQfCELIAYgC4VCGIohBiABIAYgHnx8IQEgECABhUIQiiEQIAsgEHwhCyAGIAuFQj+KIQYgAiAHIBh8fCECIA0gAoVCIIohDSAMIA18IQwgByAMhUIYiiEHIAIgByAWfHwhAiANIAKFQhCKIQ0gDCANfCEMIAcgDIVCP4ohByADIAggIHx8IQMgDiADhUIgiiEOIAkgDnwhCSAIIAmFQhiKIQggAyAIIB98fCEDIA4gA4VCEIohDiAJIA58IQkgCCAJhUI/iiEIIAQgBSASfHwhBCAPIASFQiCKIQ8gCiAPfCEKIAUgCoVCGIohBSAEIAUgGnx8IQQgDyAEhUIQiiEPIAogD3whCiAFIAqFQj+KIQUgASAFIB18fCEBIA0gAYVCIIohDSAJIA18IQkgBSAJhUIYiiEFIAEgBSAWfHwhASANIAGFQhCKIQ0gCSANfCEJIAUgCYVCP4ohBSACIAYgEnx8IQIgDiAChUIgiiEOIAogDnwhCiAGIAqFQhiKIQYgAiAGICB8fCECIA4gAoVCEIohDiAKIA58IQogBiAKhUI/iiEGIAMgByAffHwhAyAPIAOFQiCKIQ8gCyAPfCELIAcgC4VCGIohByADIAcgHnx8IQMgDyADhUIQiiEPIAsgD3whCyAHIAuFQj+KIQcgBCAIIBV8fCEEIBAgBIVCIIohECAMIBB8IQwgCCAMhUIYiiEIIAQgCCAbfHwhBCAQIASFQhCKIRAgDCAQfCEMIAggDIVCP4ohCCABIAYgEXx8IQEgECABhUIgiiEQIAsgEHwhCyAGIAuFQhiKIQYgASAGIBh8fCEBIBAgAYVCEIohECALIBB8IQsgBiALhUI/iiEGIAIgByAXfHwhAiANIAKFQiCKIQ0gDCANfCEMIAcgDIVCGIohByACIAcgFHx8IQIgDSAChUIQiiENIAwgDXwhDCAHIAyFQj+KIQcgAyAIIBp8fCEDIA4gA4VCIIohDiAJIA58IQkgCCAJhUIYiiEIIAMgCCATfHwhAyAOIAOFQhCKIQ4gCSAOfCEJIAggCYVCP4ohCCAEIAUgGXx8IQQgDyAEhUIgiiEPIAogD3whCiAFIAqFQhiKIQUgBCAFIBx8fCEEIA8gBIVCEIohDyAKIA98IQogBSAKhUI/iiEFIAEgBSAefHwhASANIAGFQiCKIQ0gCSANfCEJIAUgCYVCGIohBSABIAUgHHx8IQEgDSABhUIQiiENIAkgDXwhCSAFIAmFQj+KIQUgAiAGIBh8fCECIA4gAoVCIIohDiAKIA58IQogBiAKhUIYiiEGIAIgBiAffHwhAiAOIAKFQhCKIQ4gCiAOfCEKIAYgCoVCP4ohBiADIAcgHXx8IQMgDyADhUIgiiEPIAsgD3whCyAHIAuFQhiKIQcgAyAHIBJ8fCEDIA8gA4VCEIohDyALIA98IQsgByALhUI/iiEHIAQgCCAUfHwhBCAQIASFQiCKIRAgDCAQfCEMIAggDIVCGIohCCAEIAggGnx8IQQgECAEhUIQiiEQIAwgEHwhDCAIIAyFQj+KIQggASAGIBZ8fCEBIBAgAYVCIIohECALIBB8IQsgBiALhUIYiiEGIAEgBiARfHwhASAQIAGFQhCKIRAgCyAQfCELIAYgC4VCP4ohBiACIAcgIHx8IQIgDSAChUIgiiENIAwgDXwhDCAHIAyFQhiKIQcgAiAHIBV8fCECIA0gAoVCEIohDSAMIA18IQwgByAMhUI/iiEHIAMgCCAZfHwhAyAOIAOFQiCKIQ4gCSAOfCEJIAggCYVCGIohCCADIAggF3x8IQMgDiADhUIQiiEOIAkgDnwhCSAIIAmFQj+KIQggBCAFIBN8fCEEIA8gBIVCIIohDyAKIA98IQogBSAKhUIYiiEFIAQgBSAbfHwhBCAPIASFQhCKIQ8gCiAPfCEKIAUgCoVCP4ohBSABIAUgF3x8IQEgDSABhUIgiiENIAkgDXwhCSAFIAmFQhiKIQUgASAFICB8fCEBIA0gAYVCEIohDSAJIA18IQkgBSAJhUI/iiEFIAIgBiAffHwhAiAOIAKFQiCKIQ4gCiAOfCEKIAYgCoVCGIohBiACIAYgGnx8IQIgDiAChUIQiiEOIAogDnwhCiAGIAqFQj+KIQYgAyAHIBx8fCEDIA8gA4VCIIohDyALIA98IQsgByALhUIYiiEHIAMgByAUfHwhAyAPIAOFQhCKIQ8gCyAPfCELIAcgC4VCP4ohByAEIAggEXx8IQQgECAEhUIgiiEQIAwgEHwhDCAIIAyFQhiKIQggBCAIIBl8fCEEIBAgBIVCEIohECAMIBB8IQwgCCAMhUI/iiEIIAEgBiAdfHwhASAQIAGFQiCKIRAgCyAQfCELIAYgC4VCGIohBiABIAYgE3x8IQEgECABhUIQiiEQIAsgEHwhCyAGIAuFQj+KIQYgAiAHIB58fCECIA0gAoVCIIohDSAMIA18IQwgByAMhUIYiiEHIAIgByAYfHwhAiANIAKFQhCKIQ0gDCANfCEMIAcgDIVCP4ohByADIAggEnx8IQMgDiADhUIgiiEOIAkgDnwhCSAIIAmFQhiKIQggAyAIIBV8fCEDIA4gA4VCEIohDiAJIA58IQkgCCAJhUI/iiEIIAQgBSAbfHwhBCAPIASFQiCKIQ8gCiAPfCEKIAUgCoVCGIohBSAEIAUgFnx8IQQgDyAEhUIQiiEPIAogD3whCiAFIAqFQj+KIQUgASAFIBt8fCEBIA0gAYVCIIohDSAJIA18IQkgBSAJhUIYiiEFIAEgBSATfHwhASANIAGFQhCKIQ0gCSANfCEJIAUgCYVCP4ohBSACIAYgGXx8IQIgDiAChUIgiiEOIAogDnwhCiAGIAqFQhiKIQYgAiAGIBV8fCECIA4gAoVCEIohDiAKIA58IQogBiAKhUI/iiEGIAMgByAYfHwhAyAPIAOFQiCKIQ8gCyAPfCELIAcgC4VCGIohByADIAcgF3x8IQMgDyADhUIQiiEPIAsgD3whCyAHIAuFQj+KIQcgBCAIIBJ8fCEEIBAgBIVCIIohECAMIBB8IQwgCCAMhUIYiiEIIAQgCCAWfHwhBCAQIASFQhCKIRAgDCAQfCEMIAggDIVCP4ohCCABIAYgIHx8IQEgECABhUIgiiEQIAsgEHwhCyAGIAuFQhiKIQYgASAGIBx8fCEBIBAgAYVCEIohECALIBB8IQsgBiALhUI/iiEGIAIgByAafHwhAiANIAKFQiCKIQ0gDCANfCEMIAcgDIVCGIohByACIAcgH3x8IQIgDSAChUIQiiENIAwgDXwhDCAHIAyFQj+KIQcgAyAIIBR8fCEDIA4gA4VCIIohDiAJIA58IQkgCCAJhUIYiiEIIAMgCCAdfHwhAyAOIAOFQhCKIQ4gCSAOfCEJIAggCYVCP4ohCCAEIAUgHnx8IQQgDyAEhUIgiiEPIAogD3whCiAFIAqFQhiKIQUgBCAFIBF8fCEEIA8gBIVCEIohDyAKIA98IQogBSAKhUI/iiEFIAEgBSARfHwhASANIAGFQiCKIQ0gCSANfCEJIAUgCYVCGIohBSABIAUgEnx8IQEgDSABhUIQiiENIAkgDXwhCSAFIAmFQj+KIQUgAiAGIBN8fCECIA4gAoVCIIohDiAKIA58IQogBiAKhUIYiiEGIAIgBiAUfHwhAiAOIAKFQhCKIQ4gCiAOfCEKIAYgCoVCP4ohBiADIAcgFXx8IQMgDyADhUIgiiEPIAsgD3whCyAHIAuFQhiKIQcgAyAHIBZ8fCEDIA8gA4VCEIohDyALIA98IQsgByALhUI/iiEHIAQgCCAXfHwhBCAQIASFQiCKIRAgDCAQfCEMIAggDIVCGIohCCAEIAggGHx8IQQgECAEhUIQiiEQIAwgEHwhDCAIIAyFQj+KIQggASAGIBl8fCEBIBAgAYVCIIohECALIBB8IQsgBiALhUIYiiEGIAEgBiAafHwhASAQIAGFQhCKIRAgCyAQfCELIAYgC4VCP4ohBiACIAcgG3x8IQIgDSAChUIgiiENIAwgDXwhDCAHIAyFQhiKIQcgAiAHIBx8fCECIA0gAoVCEIohDSAMIA18IQwgByAMhUI/iiEHIAMgCCAdfHwhAyAOIAOFQiCKIQ4gCSAOfCEJIAggCYVCGIohCCADIAggHnx8IQMgDiADhUIQiiEOIAkgDnwhCSAIIAmFQj+KIQggBCAFIB98fCEEIA8gBIVCIIohDyAKIA98IQogBSAKhUIYiiEFIAQgBSAgfHwhBCAPIASFQhCKIQ8gCiAPfCEKIAUgCoVCP4ohBSABIAUgH3x8IQEgDSABhUIgiiENIAkgDXwhCSAFIAmFQhiKIQUgASAFIBt8fCEBIA0gAYVCEIohDSAJIA18IQkgBSAJhUI/iiEFIAIgBiAVfHwhAiAOIAKFQiCKIQ4gCiAOfCEKIAYgCoVCGIohBiACIAYgGXx8IQIgDiAChUIQiiEOIAogDnwhCiAGIAqFQj+KIQYgAyAHIBp8fCEDIA8gA4VCIIohDyALIA98IQsgByALhUIYiiEHIAMgByAgfHwhAyAPIAOFQhCKIQ8gCyAPfCELIAcgC4VCP4ohByAEIAggHnx8IQQgECAEhUIgiiEQIAwgEHwhDCAIIAyFQhiKIQggBCAIIBd8fCEEIBAgBIVCEIohECAMIBB8IQwgCCAMhUI/iiEIIAEgBiASfHwhASAQIAGFQiCKIRAgCyAQfCELIAYgC4VCGIohBiABIAYgHXx8IQEgECABhUIQiiEQIAsgEHwhCyAGIAuFQj+KIQYgAiAHIBF8fCECIA0gAoVCIIohDSAMIA18IQwgByAMhUIYiiEHIAIgByATfHwhAiANIAKFQhCKIQ0gDCANfCEMIAcgDIVCP4ohByADIAggHHx8IQMgDiADhUIgiiEOIAkgDnwhCSAIIAmFQhiKIQggAyAIIBh8fCEDIA4gA4VCEIohDiAJIA58IQkgCCAJhUI/iiEIIAQgBSAWfHwhBCAPIASFQiCKIQ8gCiAPfCEKIAUgCoVCGIohBSAEIAUgFHx8IQQgDyAEhUIQiiEPIAogD3whCiAFIAqFQj+KIQUgISAhKQMAIAEgCYWFNwMAICIgIikDACACIAqFhTcDACAjICMpAwAgAyALhYU3AwAgJCAkKQMAIAQgDIWFNwMAICUgJSkDACAFIA2FhTcDACAmICYpAwAgBiAOhYU3AwAgJyAnKQMAIAcgD4WFNwMAICggKCkDACAIIBCFhTcDAAs=");
    }
  });
  var bytes = require_blake2b();
  var compiled = WebAssembly.compile(bytes);
  blake2b = async (imports) => {
    const instance = await WebAssembly.instantiate(await compiled, imports);
    return instance.exports;
  };
  return blake2b;
}
var assert = nanoassert;
var b4a = browser.exports;
var wasm = null;
var wasmPromise = typeof WebAssembly !== "undefined" && requireBlake2b()().then((mod2) => {
  wasm = mod2;
});
var head = 64;
var freeList = [];
blake2bWasm.exports = Blake2b;
var BYTES_MIN = blake2bWasm.exports.BYTES_MIN = 16;
var BYTES_MAX = blake2bWasm.exports.BYTES_MAX = 64;
blake2bWasm.exports.BYTES = 32;
var KEYBYTES_MIN = blake2bWasm.exports.KEYBYTES_MIN = 16;
var KEYBYTES_MAX = blake2bWasm.exports.KEYBYTES_MAX = 64;
blake2bWasm.exports.KEYBYTES = 32;
var SALTBYTES = blake2bWasm.exports.SALTBYTES = 16;
var PERSONALBYTES = blake2bWasm.exports.PERSONALBYTES = 16;
function Blake2b(digestLength, key, salt, personal, noAssert) {
  if (!(this instanceof Blake2b)) return new Blake2b(digestLength, key, salt, personal, noAssert);
  if (!wasm) throw new Error("WASM not loaded. Wait for Blake2b.ready(cb)");
  if (!digestLength) digestLength = 32;
  if (noAssert !== true) {
    assert(digestLength >= BYTES_MIN, "digestLength must be at least " + BYTES_MIN + ", was given " + digestLength);
    assert(digestLength <= BYTES_MAX, "digestLength must be at most " + BYTES_MAX + ", was given " + digestLength);
    if (key != null) {
      assert(key instanceof Uint8Array, "key must be Uint8Array or Buffer");
      assert(key.length >= KEYBYTES_MIN, "key must be at least " + KEYBYTES_MIN + ", was given " + key.length);
      assert(key.length <= KEYBYTES_MAX, "key must be at least " + KEYBYTES_MAX + ", was given " + key.length);
    }
    if (salt != null) {
      assert(salt instanceof Uint8Array, "salt must be Uint8Array or Buffer");
      assert(salt.length === SALTBYTES, "salt must be exactly " + SALTBYTES + ", was given " + salt.length);
    }
    if (personal != null) {
      assert(personal instanceof Uint8Array, "personal must be Uint8Array or Buffer");
      assert(personal.length === PERSONALBYTES, "personal must be exactly " + PERSONALBYTES + ", was given " + personal.length);
    }
  }
  if (!freeList.length) {
    freeList.push(head);
    head += 216;
  }
  this.digestLength = digestLength;
  this.finalized = false;
  this.pointer = freeList.pop();
  this._memory = new Uint8Array(wasm.memory.buffer);
  this._memory.fill(0, 0, 64);
  this._memory[0] = this.digestLength;
  this._memory[1] = key ? key.length : 0;
  this._memory[2] = 1;
  this._memory[3] = 1;
  if (salt) this._memory.set(salt, 32);
  if (personal) this._memory.set(personal, 48);
  if (this.pointer + 216 > this._memory.length) this._realloc(this.pointer + 216);
  wasm.blake2b_init(this.pointer, this.digestLength);
  if (key) {
    this.update(key);
    this._memory.fill(0, head, head + key.length);
    this._memory[this.pointer + 200] = 128;
  }
}
Blake2b.prototype._realloc = function(size) {
  wasm.memory.grow(Math.max(0, Math.ceil(Math.abs(size - this._memory.length) / 65536)));
  this._memory = new Uint8Array(wasm.memory.buffer);
};
Blake2b.prototype.update = function(input) {
  assert(this.finalized === false, "Hash instance finalized");
  assert(input instanceof Uint8Array, "input must be Uint8Array or Buffer");
  if (head + input.length > this._memory.length) this._realloc(head + input.length);
  this._memory.set(input, head);
  wasm.blake2b_update(this.pointer, head, head + input.length);
  return this;
};
Blake2b.prototype.digest = function(enc) {
  assert(this.finalized === false, "Hash instance finalized");
  this.finalized = true;
  freeList.push(this.pointer);
  wasm.blake2b_final(this.pointer);
  if (!enc || enc === "binary") {
    return this._memory.slice(this.pointer + 128, this.pointer + 128 + this.digestLength);
  }
  if (typeof enc === "string") {
    return b4a.toString(this._memory, enc, this.pointer + 128, this.pointer + 128 + this.digestLength);
  }
  assert(enc instanceof Uint8Array && enc.length >= this.digestLength, "input must be Uint8Array or Buffer");
  for (var i = 0; i < this.digestLength; i++) {
    enc[i] = this._memory[this.pointer + 128 + i];
  }
  return enc;
};
Blake2b.prototype.final = Blake2b.prototype.digest;
Blake2b.WASM = wasm;
Blake2b.SUPPORTED = typeof WebAssembly !== "undefined";
Blake2b.ready = function(cb) {
  if (!cb) cb = noop;
  if (!wasmPromise) return cb(new Error("WebAssembly not supported"));
  return wasmPromise.then(() => cb(), cb);
};
Blake2b.prototype.ready = Blake2b.ready;
Blake2b.prototype.getPartialHash = function() {
  return this._memory.slice(this.pointer, this.pointer + 216);
};
Blake2b.prototype.setPartialHash = function(ph) {
  this._memory.set(ph, this.pointer);
};
function noop() {
}
function log22(V) {
  return ((V & 4294901760) !== 0 ? (V &= 4294901760, 16) : 0) | ((V & 4278255360) !== 0 ? (V &= 4278255360, 8) : 0) | ((V & 4042322160) !== 0 ? (V &= 4042322160, 4) : 0) | ((V & 3435973836) !== 0 ? (V &= 3435973836, 2) : 0) | (V & 2863311530) !== 0;
}
var GROTH16_PROTOCOL_ID = 1;
var PLONK_PROTOCOL_ID = 2;
var FFLONK_PROTOCOL_ID = 10;
var ZKEY_FF_HEADER_SECTION = 2;
async function readG1(fd, curve2, toObject) {
  const buff = await fd.read(curve2.G1.F.n8 * 2);
  const res = curve2.G1.fromRprLEM(buff, 0);
  return toObject ? curve2.G1.toObject(res) : res;
}
async function readG2(fd, curve2, toObject) {
  const buff = await fd.read(curve2.G2.F.n8 * 2);
  const res = curve2.G2.fromRprLEM(buff, 0);
  return toObject ? curve2.G2.toObject(res) : res;
}
async function readHeader$1(fd, sections, toObject) {
  await startReadUniqueSection(fd, sections, 1);
  const protocolId = await fd.readULE32();
  await endReadSection(fd);
  if (protocolId === GROTH16_PROTOCOL_ID) {
    return await readHeaderGroth16(fd, sections, toObject);
  } else if (protocolId === PLONK_PROTOCOL_ID) {
    return await readHeaderPlonk(fd, sections, toObject);
  } else if (protocolId === FFLONK_PROTOCOL_ID) {
    return await readHeaderFFlonk(fd, sections, toObject);
  } else {
    throw new Error("Protocol not supported: ");
  }
}
async function readHeaderGroth16(fd, sections, toObject) {
  const zkey = {};
  zkey.protocol = "groth16";
  await startReadUniqueSection(fd, sections, 2);
  const n8q = await fd.readULE32();
  zkey.n8q = n8q;
  zkey.q = await readBigInt(fd, n8q);
  const n8r = await fd.readULE32();
  zkey.n8r = n8r;
  zkey.r = await readBigInt(fd, n8r);
  zkey.curve = await getCurveFromQ(zkey.q);
  zkey.nVars = await fd.readULE32();
  zkey.nPublic = await fd.readULE32();
  zkey.domainSize = await fd.readULE32();
  zkey.power = log22(zkey.domainSize);
  zkey.vk_alpha_1 = await readG1(fd, zkey.curve, toObject);
  zkey.vk_beta_1 = await readG1(fd, zkey.curve, toObject);
  zkey.vk_beta_2 = await readG2(fd, zkey.curve, toObject);
  zkey.vk_gamma_2 = await readG2(fd, zkey.curve, toObject);
  zkey.vk_delta_1 = await readG1(fd, zkey.curve, toObject);
  zkey.vk_delta_2 = await readG2(fd, zkey.curve, toObject);
  await endReadSection(fd);
  return zkey;
}
async function readHeaderPlonk(fd, sections, toObject) {
  const zkey = {};
  zkey.protocol = "plonk";
  await startReadUniqueSection(fd, sections, 2);
  const n8q = await fd.readULE32();
  zkey.n8q = n8q;
  zkey.q = await readBigInt(fd, n8q);
  const n8r = await fd.readULE32();
  zkey.n8r = n8r;
  zkey.r = await readBigInt(fd, n8r);
  zkey.curve = await getCurveFromQ(zkey.q);
  zkey.nVars = await fd.readULE32();
  zkey.nPublic = await fd.readULE32();
  zkey.domainSize = await fd.readULE32();
  zkey.power = log22(zkey.domainSize);
  zkey.nAdditions = await fd.readULE32();
  zkey.nConstraints = await fd.readULE32();
  zkey.k1 = await fd.read(n8r);
  zkey.k2 = await fd.read(n8r);
  zkey.Qm = await readG1(fd, zkey.curve, toObject);
  zkey.Ql = await readG1(fd, zkey.curve, toObject);
  zkey.Qr = await readG1(fd, zkey.curve, toObject);
  zkey.Qo = await readG1(fd, zkey.curve, toObject);
  zkey.Qc = await readG1(fd, zkey.curve, toObject);
  zkey.S1 = await readG1(fd, zkey.curve, toObject);
  zkey.S2 = await readG1(fd, zkey.curve, toObject);
  zkey.S3 = await readG1(fd, zkey.curve, toObject);
  zkey.X_2 = await readG2(fd, zkey.curve, toObject);
  await endReadSection(fd);
  return zkey;
}
async function readHeaderFFlonk(fd, sections, toObject) {
  const zkey = {};
  zkey.protocol = "fflonk";
  zkey.protocolId = FFLONK_PROTOCOL_ID;
  await startReadUniqueSection(fd, sections, ZKEY_FF_HEADER_SECTION);
  const n8q = await fd.readULE32();
  zkey.n8q = n8q;
  zkey.q = await readBigInt(fd, n8q);
  zkey.curve = await getCurveFromQ(zkey.q);
  const n8r = await fd.readULE32();
  zkey.n8r = n8r;
  zkey.r = await readBigInt(fd, n8r);
  zkey.nVars = await fd.readULE32();
  zkey.nPublic = await fd.readULE32();
  zkey.domainSize = await fd.readULE32();
  zkey.power = log22(zkey.domainSize);
  zkey.nAdditions = await fd.readULE32();
  zkey.nConstraints = await fd.readULE32();
  zkey.k1 = await fd.read(n8r);
  zkey.k2 = await fd.read(n8r);
  zkey.w3 = await fd.read(n8r);
  zkey.w4 = await fd.read(n8r);
  zkey.w8 = await fd.read(n8r);
  zkey.wr = await fd.read(n8r);
  zkey.X_2 = await readG2(fd, zkey.curve, toObject);
  zkey.C0 = await readG1(fd, zkey.curve, toObject);
  await endReadSection(fd);
  return zkey;
}
async function writeBin(fd, witnessBin, prime) {
  await startWriteSection(fd, 1);
  const n8 = (Math.floor((Scalar.bitLength(prime) - 1) / 64) + 1) * 8;
  await fd.writeULE32(n8);
  await writeBigInt(fd, prime, n8);
  if (witnessBin.byteLength % n8 != 0) {
    throw new Error("Invalid witness length");
  }
  await fd.writeULE32(witnessBin.byteLength / n8);
  await endWriteSection(fd);
  await startWriteSection(fd, 2);
  await fd.write(witnessBin);
  await endWriteSection(fd);
}
async function readHeader(fd, sections) {
  await startReadUniqueSection(fd, sections, 1);
  const n8 = await fd.readULE32();
  const q = await readBigInt(fd, n8);
  const nWitness = await fd.readULE32();
  await endReadSection(fd);
  return { n8, q, nWitness };
}
var { stringifyBigInts: stringifyBigInts$4 } = utils;
async function groth16Prove(zkeyFileName, witnessFileName, logger) {
  const { fd: fdWtns, sections: sectionsWtns } = await readBinFile(witnessFileName, "wtns", 2);
  const wtns = await readHeader(fdWtns, sectionsWtns);
  const { fd: fdZKey, sections: sectionsZKey } = await readBinFile(zkeyFileName, "zkey", 2);
  const zkey = await readHeader$1(fdZKey, sectionsZKey);
  if (zkey.protocol != "groth16") {
    throw new Error("zkey file is not groth16");
  }
  if (!Scalar.eq(zkey.r, wtns.q)) {
    throw new Error("Curve of the witness does not match the curve of the proving key");
  }
  if (wtns.nWitness != zkey.nVars) {
    throw new Error(`Invalid witness length. Circuit: ${zkey.nVars}, witness: ${wtns.nWitness}`);
  }
  const curve2 = zkey.curve;
  const Fr = curve2.Fr;
  const G1 = curve2.G1;
  const G2 = curve2.G2;
  const power = log22(zkey.domainSize);
  if (logger) logger.debug("Reading Wtns");
  const buffWitness = await readSection(fdWtns, sectionsWtns, 2);
  if (logger) logger.debug("Reading Coeffs");
  const buffCoeffs = await readSection(fdZKey, sectionsZKey, 4);
  if (logger) logger.debug("Building ABC");
  const [buffA_T, buffB_T, buffC_T] = await buildABC1(curve2, zkey, buffWitness, buffCoeffs, logger);
  const inc = power == Fr.s ? curve2.Fr.shift : curve2.Fr.w[power + 1];
  const buffA = await Fr.ifft(buffA_T, "", "", logger, "IFFT_A");
  const buffAodd = await Fr.batchApplyKey(buffA, Fr.e(1), inc);
  const buffAodd_T = await Fr.fft(buffAodd, "", "", logger, "FFT_A");
  const buffB = await Fr.ifft(buffB_T, "", "", logger, "IFFT_B");
  const buffBodd = await Fr.batchApplyKey(buffB, Fr.e(1), inc);
  const buffBodd_T = await Fr.fft(buffBodd, "", "", logger, "FFT_B");
  const buffC = await Fr.ifft(buffC_T, "", "", logger, "IFFT_C");
  const buffCodd = await Fr.batchApplyKey(buffC, Fr.e(1), inc);
  const buffCodd_T = await Fr.fft(buffCodd, "", "", logger, "FFT_C");
  if (logger) logger.debug("Join ABC");
  const buffPodd_T = await joinABC(curve2, zkey, buffAodd_T, buffBodd_T, buffCodd_T, logger);
  let proof = {};
  if (logger) logger.debug("Reading A Points");
  const buffBasesA = await readSection(fdZKey, sectionsZKey, 5);
  proof.pi_a = await curve2.G1.multiExpAffine(buffBasesA, buffWitness, logger, "multiexp A");
  if (logger) logger.debug("Reading B1 Points");
  const buffBasesB1 = await readSection(fdZKey, sectionsZKey, 6);
  let pib1 = await curve2.G1.multiExpAffine(buffBasesB1, buffWitness, logger, "multiexp B1");
  if (logger) logger.debug("Reading B2 Points");
  const buffBasesB2 = await readSection(fdZKey, sectionsZKey, 7);
  proof.pi_b = await curve2.G2.multiExpAffine(buffBasesB2, buffWitness, logger, "multiexp B2");
  if (logger) logger.debug("Reading C Points");
  const buffBasesC = await readSection(fdZKey, sectionsZKey, 8);
  proof.pi_c = await curve2.G1.multiExpAffine(buffBasesC, buffWitness.slice((zkey.nPublic + 1) * curve2.Fr.n8), logger, "multiexp C");
  if (logger) logger.debug("Reading H Points");
  const buffBasesH = await readSection(fdZKey, sectionsZKey, 9);
  const resH = await curve2.G1.multiExpAffine(buffBasesH, buffPodd_T, logger, "multiexp H");
  const r = curve2.Fr.random();
  const s = curve2.Fr.random();
  proof.pi_a = G1.add(proof.pi_a, zkey.vk_alpha_1);
  proof.pi_a = G1.add(proof.pi_a, G1.timesFr(zkey.vk_delta_1, r));
  proof.pi_b = G2.add(proof.pi_b, zkey.vk_beta_2);
  proof.pi_b = G2.add(proof.pi_b, G2.timesFr(zkey.vk_delta_2, s));
  pib1 = G1.add(pib1, zkey.vk_beta_1);
  pib1 = G1.add(pib1, G1.timesFr(zkey.vk_delta_1, s));
  proof.pi_c = G1.add(proof.pi_c, resH);
  proof.pi_c = G1.add(proof.pi_c, G1.timesFr(proof.pi_a, s));
  proof.pi_c = G1.add(proof.pi_c, G1.timesFr(pib1, r));
  proof.pi_c = G1.add(proof.pi_c, G1.timesFr(zkey.vk_delta_1, Fr.neg(Fr.mul(r, s))));
  let publicSignals = [];
  for (let i = 1; i <= zkey.nPublic; i++) {
    const b = buffWitness.slice(i * Fr.n8, i * Fr.n8 + Fr.n8);
    publicSignals.push(Scalar.fromRprLE(b));
  }
  proof.pi_a = G1.toObject(G1.toAffine(proof.pi_a));
  proof.pi_b = G2.toObject(G2.toAffine(proof.pi_b));
  proof.pi_c = G1.toObject(G1.toAffine(proof.pi_c));
  proof.protocol = "groth16";
  proof.curve = curve2.name;
  await fdZKey.close();
  await fdWtns.close();
  proof = stringifyBigInts$4(proof);
  publicSignals = stringifyBigInts$4(publicSignals);
  return { proof, publicSignals };
}
async function buildABC1(curve2, zkey, witness, coeffs, logger) {
  const n8 = curve2.Fr.n8;
  const sCoef = 4 * 3 + zkey.n8r;
  const nCoef = (coeffs.byteLength - 4) / sCoef;
  const outBuffA = new BigBuffer(zkey.domainSize * n8);
  const outBuffB = new BigBuffer(zkey.domainSize * n8);
  const outBuffC = new BigBuffer(zkey.domainSize * n8);
  const outBuf = [outBuffA, outBuffB];
  for (let i = 0; i < nCoef; i++) {
    if (logger && i % 1e6 == 0) logger.debug(`QAP AB: ${i}/${nCoef}`);
    const buffCoef = coeffs.slice(4 + i * sCoef, 4 + i * sCoef + sCoef);
    const buffCoefV = new DataView(buffCoef.buffer);
    const m = buffCoefV.getUint32(0, true);
    const c = buffCoefV.getUint32(4, true);
    const s = buffCoefV.getUint32(8, true);
    const coef = buffCoef.slice(12, 12 + n8);
    outBuf[m].set(
      curve2.Fr.add(
        outBuf[m].slice(c * n8, c * n8 + n8),
        curve2.Fr.mul(coef, witness.slice(s * n8, s * n8 + n8))
      ),
      c * n8
    );
  }
  for (let i = 0; i < zkey.domainSize; i++) {
    if (logger && i % 1e6 == 0) logger.debug(`QAP C: ${i}/${zkey.domainSize}`);
    outBuffC.set(
      curve2.Fr.mul(
        outBuffA.slice(i * n8, i * n8 + n8),
        outBuffB.slice(i * n8, i * n8 + n8)
      ),
      i * n8
    );
  }
  return [outBuffA, outBuffB, outBuffC];
}
async function joinABC(curve2, zkey, a, b, c, logger) {
  const MAX_CHUNK_SIZE = 1 << 22;
  const n8 = curve2.Fr.n8;
  const nElements = Math.floor(a.byteLength / curve2.Fr.n8);
  const promises = [];
  for (let i = 0; i < nElements; i += MAX_CHUNK_SIZE) {
    if (logger) logger.debug(`JoinABC: ${i}/${nElements}`);
    const n = Math.min(nElements - i, MAX_CHUNK_SIZE);
    const task = [];
    const aChunk = a.slice(i * n8, (i + n) * n8);
    const bChunk = b.slice(i * n8, (i + n) * n8);
    const cChunk = c.slice(i * n8, (i + n) * n8);
    task.push({ cmd: "ALLOCSET", var: 0, buff: aChunk });
    task.push({ cmd: "ALLOCSET", var: 1, buff: bChunk });
    task.push({ cmd: "ALLOCSET", var: 2, buff: cChunk });
    task.push({ cmd: "ALLOC", var: 3, len: n * n8 });
    task.push({ cmd: "CALL", fnName: "qap_joinABC", params: [
      { var: 0 },
      { var: 1 },
      { var: 2 },
      { val: n },
      { var: 3 }
    ] });
    task.push({ cmd: "CALL", fnName: "frm_batchFromMontgomery", params: [
      { var: 3 },
      { val: n },
      { var: 3 }
    ] });
    task.push({ cmd: "GET", out: 0, var: 3, len: n * n8 });
    promises.push(curve2.tm.queueAction(task));
  }
  const result = await Promise.all(promises);
  let outBuff;
  if (a instanceof BigBuffer) {
    outBuff = new BigBuffer(a.byteLength);
  } else {
    outBuff = new Uint8Array(a.byteLength);
  }
  let p = 0;
  for (let i = 0; i < result.length; i++) {
    outBuff.set(result[i][0], p);
    p += result[i][0].byteLength;
  }
  return outBuff;
}
function flatArray(a) {
  var res = [];
  fillArray(res, a);
  return res;
  function fillArray(res2, a2) {
    if (Array.isArray(a2)) {
      for (let i = 0; i < a2.length; i++) {
        fillArray(res2, a2[i]);
      }
    } else {
      res2.push(a2);
    }
  }
}
function normalize(n, prime) {
  let res = BigInt(n) % prime;
  if (res < 0) res += prime;
  return res;
}
function fnvHash(str) {
  const uint64_max = BigInt(2) ** BigInt(64);
  let hash = BigInt("0xCBF29CE484222325");
  for (var i = 0; i < str.length; i++) {
    hash ^= BigInt(str[i].charCodeAt());
    hash *= BigInt(1099511628211);
    hash %= uint64_max;
  }
  let shash = hash.toString(16);
  let n = 16 - shash.length;
  shash = "0".repeat(n).concat(shash);
  return shash;
}
function toArray32(s, size) {
  const res = [];
  let rem = BigInt(s);
  const radix = BigInt(4294967296);
  while (rem) {
    res.unshift(Number(rem % radix));
    rem = rem / radix;
  }
  if (size) {
    var i = size - res.length;
    while (i > 0) {
      res.unshift(0);
      i--;
    }
  }
  return res;
}
async function builder(code, options) {
  options = options || {};
  let memorySize = 32767;
  let memory;
  let memoryAllocated = false;
  while (!memoryAllocated) {
    try {
      memory = new WebAssembly.Memory({ initial: memorySize });
      memoryAllocated = true;
    } catch (err) {
      if (memorySize === 1) {
        throw err;
      }
      console.warn("Could not allocate " + memorySize * 1024 * 64 + " bytes. This may cause severe instability. Trying with " + memorySize * 1024 * 64 / 2 + " bytes");
      memorySize = Math.floor(memorySize / 2);
    }
  }
  const wasmModule = await WebAssembly.compile(code);
  let wc;
  let errStr = "";
  let msgStr = "";
  let majorVersion = 1;
  let minorVersion = 0;
  let patchVersion = 0;
  const instance = await WebAssembly.instantiate(wasmModule, {
    env: {
      "memory": memory
    },
    runtime: {
      exceptionHandler: function(code2) {
        let err;
        if (code2 == 1) {
          err = "Signal not found. ";
        } else if (code2 == 2) {
          err = "Too many signals set. ";
        } else if (code2 == 3) {
          err = "Signal already set. ";
        } else if (code2 == 4) {
          err = "Assert Failed. ";
        } else if (code2 == 5) {
          err = "Not enough memory. ";
        } else if (code2 == 6) {
          err = "Input signal array access exceeds the size. ";
        } else {
          err = "Unknown error. ";
        }
        console.error("ERROR: ", code2, errStr);
        throw new Error(err + errStr);
      },
      // A new way of logging messages was added in Circom 2.0.7 that requires 2 new imports
      // `printErrorMessage` and `writeBufferMessage`.
      printErrorMessage: function() {
        errStr += getMessage() + "\n";
      },
      writeBufferMessage: function() {
        const msg = getMessage();
        if (msg === "\n") {
          console.log(msgStr);
          msgStr = "";
        } else {
          if (msgStr !== "") {
            msgStr += " ";
          }
          msgStr += msg;
        }
      },
      showSharedRWMemory: function() {
        const shared_rw_memory_size = instance.exports.getFieldNumLen32();
        const arr = new Uint32Array(shared_rw_memory_size);
        for (let j = 0; j < shared_rw_memory_size; j++) {
          arr[shared_rw_memory_size - 1 - j] = instance.exports.readSharedRWMemory(j);
        }
        if (majorVersion >= 2 && (minorVersion >= 1 || patchVersion >= 7)) {
          if (msgStr !== "") {
            msgStr += " ";
          }
          const msg = Scalar.fromArray(arr, 4294967296).toString();
          msgStr += msg;
        } else {
          console.log(Scalar.fromArray(arr, 4294967296));
        }
      },
      error: function(code2, pstr, a, b, c, d) {
        let errStr2;
        if (code2 == 7) {
          errStr2 = p2str(pstr) + " " + wc.getFr(b).toString() + " != " + wc.getFr(c).toString() + " " + p2str(d);
        } else if (code2 == 9) {
          errStr2 = p2str(pstr) + " " + wc.getFr(b).toString() + " " + p2str(c);
        } else if (code2 == 5 && options.sym) {
          errStr2 = p2str(pstr) + " " + options.sym.labelIdx2Name[c];
        } else {
          errStr2 = p2str(pstr) + " " + a + " " + b + " " + c + " " + d;
        }
        console.log("ERROR: ", code2, errStr2);
        throw new Error(errStr2);
      },
      log: function(a) {
        console.log(wc.getFr(a).toString());
      },
      logGetSignal: function(signal, pVal) {
        if (options.logGetSignal) {
          options.logGetSignal(signal, wc.getFr(pVal));
        }
      },
      logSetSignal: function(signal, pVal) {
        if (options.logSetSignal) {
          options.logSetSignal(signal, wc.getFr(pVal));
        }
      },
      logStartComponent: function(cIdx) {
        if (options.logStartComponent) {
          options.logStartComponent(cIdx);
        }
      },
      logFinishComponent: function(cIdx) {
        if (options.logFinishComponent) {
          options.logFinishComponent(cIdx);
        }
      }
    }
  });
  if (typeof instance.exports.getVersion == "function") {
    majorVersion = instance.exports.getVersion();
  }
  if (typeof instance.exports.getMinorVersion == "function") {
    minorVersion = instance.exports.getMinorVersion();
  }
  if (typeof instance.exports.getPatchVersion == "function") {
    patchVersion = instance.exports.getPatchVersion();
  }
  const sanityCheck = options && (options.sanityCheck || options.logGetSignal || options.logSetSignal || options.logStartComponent || options.logFinishComponent);
  if (majorVersion === 2) {
    wc = new WitnessCalculatorCircom2(instance, sanityCheck);
  } else {
    wc = new WitnessCalculatorCircom1(memory, instance, sanityCheck);
  }
  return wc;
  function getMessage() {
    var message = "";
    var c = instance.exports.getMessageChar();
    while (c != 0) {
      message += String.fromCharCode(c);
      c = instance.exports.getMessageChar();
    }
    return message;
  }
  function p2str(p) {
    const i8 = new Uint8Array(memory.buffer);
    const bytes = [];
    for (let i = 0; i8[p + i] > 0; i++) bytes.push(i8[p + i]);
    return String.fromCharCode.apply(null, bytes);
  }
}
var WitnessCalculatorCircom1 = class {
  constructor(memory, instance, sanityCheck) {
    this.memory = memory;
    this.i32 = new Uint32Array(memory.buffer);
    this.instance = instance;
    this.n32 = (this.instance.exports.getFrLen() >> 2) - 2;
    const pRawPrime = this.instance.exports.getPRawPrime();
    const arr = new Array(this.n32);
    for (let i = 0; i < this.n32; i++) {
      arr[this.n32 - 1 - i] = this.i32[(pRawPrime >> 2) + i];
    }
    this.prime = Scalar.fromArray(arr, 4294967296);
    this.Fr = new ZqField(this.prime);
    this.mask32 = Scalar.fromString("FFFFFFFF", 16);
    this.NVars = this.instance.exports.getNVars();
    this.n64 = Math.floor((this.Fr.bitLength - 1) / 64) + 1;
    this.R = this.Fr.e(Scalar.shiftLeft(1, this.n64 * 64));
    this.RInv = this.Fr.inv(this.R);
    this.sanityCheck = sanityCheck;
  }
  circom_version() {
    return 1;
  }
  async _doCalculateWitness(input, sanityCheck) {
    this.instance.exports.init(this.sanityCheck || sanityCheck ? 1 : 0);
    const pSigOffset = this.allocInt();
    const pFr = this.allocFr();
    const keys = Object.keys(input);
    keys.forEach((k) => {
      const h = fnvHash(k);
      const hMSB = parseInt(h.slice(0, 8), 16);
      const hLSB = parseInt(h.slice(8, 16), 16);
      try {
        this.instance.exports.getSignalOffset32(pSigOffset, 0, hMSB, hLSB);
      } catch (err) {
        throw new Error(`Signal ${k} is not an input of the circuit.`);
      }
      const sigOffset = this.getInt(pSigOffset);
      const fArr = flatArray(input[k]);
      for (let i = 0; i < fArr.length; i++) {
        this.setFr(pFr, fArr[i]);
        this.instance.exports.setSignal(0, 0, sigOffset + i, pFr);
      }
    });
  }
  async calculateWitness(input, sanityCheck) {
    const self2 = this;
    const old0 = self2.i32[0];
    const w = [];
    await self2._doCalculateWitness(input, sanityCheck);
    for (let i = 0; i < self2.NVars; i++) {
      const pWitness = self2.instance.exports.getPWitness(i);
      w.push(self2.getFr(pWitness));
    }
    self2.i32[0] = old0;
    return w;
  }
  async calculateBinWitness(input, sanityCheck) {
    const self2 = this;
    const old0 = self2.i32[0];
    await self2._doCalculateWitness(input, sanityCheck);
    const pWitnessBuffer = self2.instance.exports.getWitnessBuffer();
    self2.i32[0] = old0;
    const buff = self2.memory.buffer.slice(pWitnessBuffer, pWitnessBuffer + self2.NVars * self2.n64 * 8);
    return new Uint8Array(buff);
  }
  allocInt() {
    const p = this.i32[0];
    this.i32[0] = p + 8;
    return p;
  }
  allocFr() {
    const p = this.i32[0];
    this.i32[0] = p + this.n32 * 4 + 8;
    return p;
  }
  getInt(p) {
    return this.i32[p >> 2];
  }
  setInt(p, v) {
    this.i32[p >> 2] = v;
  }
  getFr(p) {
    const self2 = this;
    const idx = p >> 2;
    if (self2.i32[idx + 1] & 2147483648) {
      const arr = new Array(self2.n32);
      for (let i = 0; i < self2.n32; i++) {
        arr[self2.n32 - 1 - i] = self2.i32[idx + 2 + i];
      }
      const res = self2.Fr.e(Scalar.fromArray(arr, 4294967296));
      if (self2.i32[idx + 1] & 1073741824) {
        return fromMontgomery(res);
      } else {
        return res;
      }
    } else {
      if (self2.i32[idx] & 2147483648) {
        return self2.Fr.e(self2.i32[idx] - 4294967296);
      } else {
        return self2.Fr.e(self2.i32[idx]);
      }
    }
    function fromMontgomery(n) {
      return self2.Fr.mul(self2.RInv, n);
    }
  }
  setFr(p, v) {
    const self2 = this;
    v = self2.Fr.e(v);
    const minShort = self2.Fr.neg(self2.Fr.e("80000000", 16));
    const maxShort = self2.Fr.e("7FFFFFFF", 16);
    if (self2.Fr.geq(v, minShort) && self2.Fr.leq(v, maxShort)) {
      let a;
      if (self2.Fr.geq(v, self2.Fr.zero)) {
        a = Scalar.toNumber(v);
      } else {
        a = Scalar.toNumber(self2.Fr.sub(v, minShort));
        a = a - 2147483648;
        a = 4294967296 + a;
      }
      self2.i32[p >> 2] = a;
      self2.i32[(p >> 2) + 1] = 0;
      return;
    }
    self2.i32[p >> 2] = 0;
    self2.i32[(p >> 2) + 1] = 2147483648;
    const arr = Scalar.toArray(v, 4294967296);
    for (let i = 0; i < self2.n32; i++) {
      const idx = arr.length - 1 - i;
      if (idx >= 0) {
        self2.i32[(p >> 2) + 2 + i] = arr[idx];
      } else {
        self2.i32[(p >> 2) + 2 + i] = 0;
      }
    }
  }
};
var WitnessCalculatorCircom2 = class {
  constructor(instance, sanityCheck) {
    this.instance = instance;
    this.version = this.instance.exports.getVersion();
    this.n32 = this.instance.exports.getFieldNumLen32();
    this.instance.exports.getRawPrime();
    const arr = new Uint32Array(this.n32);
    for (let i = 0; i < this.n32; i++) {
      arr[this.n32 - 1 - i] = this.instance.exports.readSharedRWMemory(i);
    }
    this.prime = Scalar.fromArray(arr, 4294967296);
    this.witnessSize = this.instance.exports.getWitnessSize();
    this.sanityCheck = sanityCheck;
  }
  circom_version() {
    return this.instance.exports.getVersion();
  }
  async _doCalculateWitness(input, sanityCheck) {
    this.instance.exports.init(this.sanityCheck || sanityCheck ? 1 : 0);
    const keys = Object.keys(input);
    var input_counter = 0;
    keys.forEach((k) => {
      const h = fnvHash(k);
      const hMSB = parseInt(h.slice(0, 8), 16);
      const hLSB = parseInt(h.slice(8, 16), 16);
      const fArr = flatArray(input[k]);
      if (typeof this.instance.exports.getInputSignalSize === "function") {
        let signalSize = this.instance.exports.getInputSignalSize(hMSB, hLSB);
        if (signalSize < 0) {
          throw new Error(`Signal ${k} not found
`);
        }
        if (fArr.length < signalSize) {
          throw new Error(`Not enough values for input signal ${k}
`);
        }
        if (fArr.length > signalSize) {
          throw new Error(`Too many values for input signal ${k}
`);
        }
      }
      for (let i = 0; i < fArr.length; i++) {
        const arrFr = toArray32(normalize(fArr[i], this.prime), this.n32);
        for (let j = 0; j < this.n32; j++) {
          this.instance.exports.writeSharedRWMemory(j, arrFr[this.n32 - 1 - j]);
        }
        try {
          this.instance.exports.setInputSignal(hMSB, hLSB, i);
          input_counter++;
        } catch (err) {
          throw new Error(err);
        }
      }
    });
    if (input_counter < this.instance.exports.getInputSize()) {
      throw new Error(`Not all inputs have been set. Only ${input_counter} out of ${this.instance.exports.getInputSize()}`);
    }
  }
  async calculateWitness(input, sanityCheck) {
    const w = [];
    await this._doCalculateWitness(input, sanityCheck);
    for (let i = 0; i < this.witnessSize; i++) {
      this.instance.exports.getWitness(i);
      const arr = new Uint32Array(this.n32);
      for (let j = 0; j < this.n32; j++) {
        arr[this.n32 - 1 - j] = this.instance.exports.readSharedRWMemory(j);
      }
      w.push(Scalar.fromArray(arr, 4294967296));
    }
    return w;
  }
  async calculateWTNSBin(input, sanityCheck) {
    const buff32 = new Uint32Array(this.witnessSize * this.n32 + this.n32 + 11);
    const buff = new Uint8Array(buff32.buffer);
    await this._doCalculateWitness(input, sanityCheck);
    buff[0] = "w".charCodeAt(0);
    buff[1] = "t".charCodeAt(0);
    buff[2] = "n".charCodeAt(0);
    buff[3] = "s".charCodeAt(0);
    buff32[1] = 2;
    buff32[2] = 2;
    buff32[3] = 1;
    const n8 = this.n32 * 4;
    const idSection1length = 8 + n8;
    const idSection1lengthHex = idSection1length.toString(16);
    buff32[4] = parseInt(idSection1lengthHex.slice(0, 8), 16);
    buff32[5] = parseInt(idSection1lengthHex.slice(8, 16), 16);
    buff32[6] = n8;
    this.instance.exports.getRawPrime();
    var pos = 7;
    for (let j = 0; j < this.n32; j++) {
      buff32[pos + j] = this.instance.exports.readSharedRWMemory(j);
    }
    pos += this.n32;
    buff32[pos] = this.witnessSize;
    pos++;
    buff32[pos] = 2;
    pos++;
    const idSection2length = n8 * this.witnessSize;
    const idSection2lengthHex = idSection2length.toString(16);
    buff32[pos] = parseInt(idSection2lengthHex.slice(0, 8), 16);
    buff32[pos + 1] = parseInt(idSection2lengthHex.slice(8, 16), 16);
    pos += 2;
    for (let i = 0; i < this.witnessSize; i++) {
      this.instance.exports.getWitness(i);
      for (let j = 0; j < this.n32; j++) {
        buff32[pos + j] = this.instance.exports.readSharedRWMemory(j);
      }
      pos += this.n32;
    }
    return buff;
  }
};
var { unstringifyBigInts: unstringifyBigInts$b } = utils;
async function wtnsCalculate(_input, wasmFileName, wtnsFileName, options) {
  const input = unstringifyBigInts$b(_input);
  const fdWasm = await readExisting(wasmFileName);
  const wasm2 = await fdWasm.read(fdWasm.totalSize);
  await fdWasm.close();
  const wc = await builder(wasm2);
  if (wc.circom_version() == 1) {
    const w = await wc.calculateBinWitness(input);
    const fdWtns = await createBinFile(wtnsFileName, "wtns", 2, 2);
    await writeBin(fdWtns, w, wc.prime);
    await fdWtns.close();
  } else {
    const fdWtns = await createOverride(wtnsFileName);
    const w = await wc.calculateWTNSBin(input);
    await fdWtns.write(w);
    await fdWtns.close();
  }
}
var { unstringifyBigInts: unstringifyBigInts$a } = utils;
async function groth16FullProve(_input, wasmFile, zkeyFileName, logger) {
  const input = unstringifyBigInts$a(_input);
  const wtns = {
    type: "mem"
  };
  await wtnsCalculate(input, wasmFile, wtns);
  return await groth16Prove(zkeyFileName, wtns, logger);
}
var { unstringifyBigInts: unstringifyBigInts$9 } = utils;
async function groth16Verify(_vk_verifier, _publicSignals, _proof, logger) {
  const vk_verifier = unstringifyBigInts$9(_vk_verifier);
  const proof = unstringifyBigInts$9(_proof);
  const publicSignals = unstringifyBigInts$9(_publicSignals);
  const curve2 = await getCurveFromName(vk_verifier.curve);
  const IC0 = curve2.G1.fromObject(vk_verifier.IC[0]);
  const IC = new Uint8Array(curve2.G1.F.n8 * 2 * publicSignals.length);
  const w = new Uint8Array(curve2.Fr.n8 * publicSignals.length);
  if (!publicInputsAreValid$1(curve2, publicSignals)) {
    if (logger) logger.error("Public inputs are not valid.");
    return false;
  }
  for (let i = 0; i < publicSignals.length; i++) {
    const buffP = curve2.G1.fromObject(vk_verifier.IC[i + 1]);
    IC.set(buffP, i * curve2.G1.F.n8 * 2);
    Scalar.toRprLE(w, curve2.Fr.n8 * i, publicSignals[i], curve2.Fr.n8);
  }
  let cpub = await curve2.G1.multiExpAffine(IC, w);
  cpub = curve2.G1.add(cpub, IC0);
  const pi_a = curve2.G1.fromObject(proof.pi_a);
  const pi_b = curve2.G2.fromObject(proof.pi_b);
  const pi_c = curve2.G1.fromObject(proof.pi_c);
  if (!isWellConstructed$1(curve2, { pi_a, pi_b, pi_c })) {
    if (logger) logger.error("Proof commitments are not valid.");
    return false;
  }
  const vk_gamma_2 = curve2.G2.fromObject(vk_verifier.vk_gamma_2);
  const vk_delta_2 = curve2.G2.fromObject(vk_verifier.vk_delta_2);
  const vk_alpha_1 = curve2.G1.fromObject(vk_verifier.vk_alpha_1);
  const vk_beta_2 = curve2.G2.fromObject(vk_verifier.vk_beta_2);
  const res = await curve2.pairingEq(
    curve2.G1.neg(pi_a),
    pi_b,
    cpub,
    vk_gamma_2,
    pi_c,
    vk_delta_2,
    vk_alpha_1,
    vk_beta_2
  );
  if (!res) {
    if (logger) logger.error("Invalid proof");
    return false;
  }
  if (logger) logger.info("OK!");
  return true;
}
function isWellConstructed$1(curve2, proof) {
  const G1 = curve2.G1;
  const G2 = curve2.G2;
  return G1.isValid(proof.pi_a) && G2.isValid(proof.pi_b) && G1.isValid(proof.pi_c);
}
function publicInputsAreValid$1(curve2, publicInputs) {
  for (let i = 0; i < publicInputs.length; i++) {
    if (!Scalar.lt(publicInputs[i], curve2.r)) {
      return false;
    }
  }
  return true;
}
var { unstringifyBigInts: unstringifyBigInts$8 } = utils;
function p256$2(n) {
  let nstr = n.toString(16);
  while (nstr.length < 64) nstr = "0" + nstr;
  nstr = `"0x${nstr}"`;
  return nstr;
}
async function groth16ExportSolidityCallData(_proof, _pub) {
  const proof = unstringifyBigInts$8(_proof);
  const pub = unstringifyBigInts$8(_pub);
  let inputs = "";
  for (let i = 0; i < pub.length; i++) {
    if (inputs != "") inputs = inputs + ",";
    inputs = inputs + p256$2(pub[i]);
  }
  let S;
  S = `[${p256$2(proof.pi_a[0])}, ${p256$2(proof.pi_a[1])}],[[${p256$2(proof.pi_b[0][1])}, ${p256$2(proof.pi_b[0][0])}],[${p256$2(proof.pi_b[1][1])}, ${p256$2(proof.pi_b[1][0])}]],[${p256$2(proof.pi_c[0])}, ${p256$2(proof.pi_c[1])}],[${inputs}]`;
  return S;
}
var groth16 = /* @__PURE__ */ Object.freeze({
  __proto__: null,
  fullProve: groth16FullProve,
  prove: groth16Prove,
  verify: groth16Verify,
  exportSolidityCallData: groth16ExportSolidityCallData
});
var bls12381r2 = Scalar.e("73eda753299d7d483339d80809a1d80553bda402fffe5bfeffffffff00000001", 16);
var bn128r2 = Scalar.e("21888242871839275222246405745257275088548364400416034343698204186575808495617");
var { unstringifyBigInts: unstringifyBigInts$7 } = utils;
var { stringifyBigInts: stringifyBigInts$3 } = utils;
var { unstringifyBigInts: unstringifyBigInts$6, stringifyBigInts: stringifyBigInts$2 } = utils;
var sha3 = { exports: {} };
(function(module) {
  (function() {
    var INPUT_ERROR = "input is invalid type";
    var FINALIZE_ERROR = "finalize already called";
    var WINDOW = typeof window === "object";
    var root = WINDOW ? window : {};
    if (root.JS_SHA3_NO_WINDOW) {
      WINDOW = false;
    }
    var WEB_WORKER = !WINDOW && typeof self === "object";
    var NODE_JS = !root.JS_SHA3_NO_NODE_JS && typeof process === "object" && process.versions && process.versions.node;
    if (NODE_JS) {
      root = commonjsGlobal;
    } else if (WEB_WORKER) {
      root = self;
    }
    var COMMON_JS = !root.JS_SHA3_NO_COMMON_JS && true && module.exports;
    var ARRAY_BUFFER = !root.JS_SHA3_NO_ARRAY_BUFFER && typeof ArrayBuffer !== "undefined";
    var HEX_CHARS = "0123456789abcdef".split("");
    var SHAKE_PADDING = [31, 7936, 2031616, 520093696];
    var CSHAKE_PADDING = [4, 1024, 262144, 67108864];
    var KECCAK_PADDING = [1, 256, 65536, 16777216];
    var PADDING = [6, 1536, 393216, 100663296];
    var SHIFT = [0, 8, 16, 24];
    var RC = [
      1,
      0,
      32898,
      0,
      32906,
      2147483648,
      2147516416,
      2147483648,
      32907,
      0,
      2147483649,
      0,
      2147516545,
      2147483648,
      32777,
      2147483648,
      138,
      0,
      136,
      0,
      2147516425,
      0,
      2147483658,
      0,
      2147516555,
      0,
      139,
      2147483648,
      32905,
      2147483648,
      32771,
      2147483648,
      32770,
      2147483648,
      128,
      2147483648,
      32778,
      0,
      2147483658,
      2147483648,
      2147516545,
      2147483648,
      32896,
      2147483648,
      2147483649,
      0,
      2147516424,
      2147483648
    ];
    var BITS = [224, 256, 384, 512];
    var SHAKE_BITS = [128, 256];
    var OUTPUT_TYPES = ["hex", "buffer", "arrayBuffer", "array", "digest"];
    var CSHAKE_BYTEPAD = {
      "128": 168,
      "256": 136
    };
    if (root.JS_SHA3_NO_NODE_JS || !Array.isArray) {
      Array.isArray = function(obj) {
        return Object.prototype.toString.call(obj) === "[object Array]";
      };
    }
    if (ARRAY_BUFFER && (root.JS_SHA3_NO_ARRAY_BUFFER_IS_VIEW || !ArrayBuffer.isView)) {
      ArrayBuffer.isView = function(obj) {
        return typeof obj === "object" && obj.buffer && obj.buffer.constructor === ArrayBuffer;
      };
    }
    var createOutputMethod = function(bits3, padding, outputType) {
      return function(message) {
        return new Keccak(bits3, padding, bits3).update(message)[outputType]();
      };
    };
    var createShakeOutputMethod = function(bits3, padding, outputType) {
      return function(message, outputBits) {
        return new Keccak(bits3, padding, outputBits).update(message)[outputType]();
      };
    };
    var createCshakeOutputMethod = function(bits3, padding, outputType) {
      return function(message, outputBits, n, s) {
        return methods["cshake" + bits3].update(message, outputBits, n, s)[outputType]();
      };
    };
    var createKmacOutputMethod = function(bits3, padding, outputType) {
      return function(key, message, outputBits, s) {
        return methods["kmac" + bits3].update(key, message, outputBits, s)[outputType]();
      };
    };
    var createOutputMethods = function(method, createMethod2, bits3, padding) {
      for (var i2 = 0; i2 < OUTPUT_TYPES.length; ++i2) {
        var type = OUTPUT_TYPES[i2];
        method[type] = createMethod2(bits3, padding, type);
      }
      return method;
    };
    var createMethod = function(bits3, padding) {
      var method = createOutputMethod(bits3, padding, "hex");
      method.create = function() {
        return new Keccak(bits3, padding, bits3);
      };
      method.update = function(message) {
        return method.create().update(message);
      };
      return createOutputMethods(method, createOutputMethod, bits3, padding);
    };
    var createShakeMethod = function(bits3, padding) {
      var method = createShakeOutputMethod(bits3, padding, "hex");
      method.create = function(outputBits) {
        return new Keccak(bits3, padding, outputBits);
      };
      method.update = function(message, outputBits) {
        return method.create(outputBits).update(message);
      };
      return createOutputMethods(method, createShakeOutputMethod, bits3, padding);
    };
    var createCshakeMethod = function(bits3, padding) {
      var w = CSHAKE_BYTEPAD[bits3];
      var method = createCshakeOutputMethod(bits3, padding, "hex");
      method.create = function(outputBits, n, s) {
        if (!n && !s) {
          return methods["shake" + bits3].create(outputBits);
        } else {
          return new Keccak(bits3, padding, outputBits).bytepad([n, s], w);
        }
      };
      method.update = function(message, outputBits, n, s) {
        return method.create(outputBits, n, s).update(message);
      };
      return createOutputMethods(method, createCshakeOutputMethod, bits3, padding);
    };
    var createKmacMethod = function(bits3, padding) {
      var w = CSHAKE_BYTEPAD[bits3];
      var method = createKmacOutputMethod(bits3, padding, "hex");
      method.create = function(key, outputBits, s) {
        return new Kmac(bits3, padding, outputBits).bytepad(["KMAC", s], w).bytepad([key], w);
      };
      method.update = function(key, message, outputBits, s) {
        return method.create(key, outputBits, s).update(message);
      };
      return createOutputMethods(method, createKmacOutputMethod, bits3, padding);
    };
    var algorithms = [
      { name: "keccak", padding: KECCAK_PADDING, bits: BITS, createMethod },
      { name: "sha3", padding: PADDING, bits: BITS, createMethod },
      { name: "shake", padding: SHAKE_PADDING, bits: SHAKE_BITS, createMethod: createShakeMethod },
      { name: "cshake", padding: CSHAKE_PADDING, bits: SHAKE_BITS, createMethod: createCshakeMethod },
      { name: "kmac", padding: CSHAKE_PADDING, bits: SHAKE_BITS, createMethod: createKmacMethod }
    ];
    var methods = {}, methodNames = [];
    for (var i = 0; i < algorithms.length; ++i) {
      var algorithm = algorithms[i];
      var bits2 = algorithm.bits;
      for (var j = 0; j < bits2.length; ++j) {
        var methodName = algorithm.name + "_" + bits2[j];
        methodNames.push(methodName);
        methods[methodName] = algorithm.createMethod(bits2[j], algorithm.padding);
        if (algorithm.name !== "sha3") {
          var newMethodName = algorithm.name + bits2[j];
          methodNames.push(newMethodName);
          methods[newMethodName] = methods[methodName];
        }
      }
    }
    function Keccak(bits3, padding, outputBits) {
      this.blocks = [];
      this.s = [];
      this.padding = padding;
      this.outputBits = outputBits;
      this.reset = true;
      this.finalized = false;
      this.block = 0;
      this.start = 0;
      this.blockCount = 1600 - (bits3 << 1) >> 5;
      this.byteCount = this.blockCount << 2;
      this.outputBlocks = outputBits >> 5;
      this.extraBytes = (outputBits & 31) >> 3;
      for (var i2 = 0; i2 < 50; ++i2) {
        this.s[i2] = 0;
      }
    }
    Keccak.prototype.update = function(message) {
      if (this.finalized) {
        throw new Error(FINALIZE_ERROR);
      }
      var notString, type = typeof message;
      if (type !== "string") {
        if (type === "object") {
          if (message === null) {
            throw new Error(INPUT_ERROR);
          } else if (ARRAY_BUFFER && message.constructor === ArrayBuffer) {
            message = new Uint8Array(message);
          } else if (!Array.isArray(message)) {
            if (!ARRAY_BUFFER || !ArrayBuffer.isView(message)) {
              throw new Error(INPUT_ERROR);
            }
          }
        } else {
          throw new Error(INPUT_ERROR);
        }
        notString = true;
      }
      var blocks = this.blocks, byteCount = this.byteCount, length = message.length, blockCount = this.blockCount, index = 0, s = this.s, i2, code;
      while (index < length) {
        if (this.reset) {
          this.reset = false;
          blocks[0] = this.block;
          for (i2 = 1; i2 < blockCount + 1; ++i2) {
            blocks[i2] = 0;
          }
        }
        if (notString) {
          for (i2 = this.start; index < length && i2 < byteCount; ++index) {
            blocks[i2 >> 2] |= message[index] << SHIFT[i2++ & 3];
          }
        } else {
          for (i2 = this.start; index < length && i2 < byteCount; ++index) {
            code = message.charCodeAt(index);
            if (code < 128) {
              blocks[i2 >> 2] |= code << SHIFT[i2++ & 3];
            } else if (code < 2048) {
              blocks[i2 >> 2] |= (192 | code >> 6) << SHIFT[i2++ & 3];
              blocks[i2 >> 2] |= (128 | code & 63) << SHIFT[i2++ & 3];
            } else if (code < 55296 || code >= 57344) {
              blocks[i2 >> 2] |= (224 | code >> 12) << SHIFT[i2++ & 3];
              blocks[i2 >> 2] |= (128 | code >> 6 & 63) << SHIFT[i2++ & 3];
              blocks[i2 >> 2] |= (128 | code & 63) << SHIFT[i2++ & 3];
            } else {
              code = 65536 + ((code & 1023) << 10 | message.charCodeAt(++index) & 1023);
              blocks[i2 >> 2] |= (240 | code >> 18) << SHIFT[i2++ & 3];
              blocks[i2 >> 2] |= (128 | code >> 12 & 63) << SHIFT[i2++ & 3];
              blocks[i2 >> 2] |= (128 | code >> 6 & 63) << SHIFT[i2++ & 3];
              blocks[i2 >> 2] |= (128 | code & 63) << SHIFT[i2++ & 3];
            }
          }
        }
        this.lastByteIndex = i2;
        if (i2 >= byteCount) {
          this.start = i2 - byteCount;
          this.block = blocks[blockCount];
          for (i2 = 0; i2 < blockCount; ++i2) {
            s[i2] ^= blocks[i2];
          }
          f(s);
          this.reset = true;
        } else {
          this.start = i2;
        }
      }
      return this;
    };
    Keccak.prototype.encode = function(x, right) {
      var o = x & 255, n = 1;
      var bytes = [o];
      x = x >> 8;
      o = x & 255;
      while (o > 0) {
        bytes.unshift(o);
        x = x >> 8;
        o = x & 255;
        ++n;
      }
      if (right) {
        bytes.push(n);
      } else {
        bytes.unshift(n);
      }
      this.update(bytes);
      return bytes.length;
    };
    Keccak.prototype.encodeString = function(str) {
      var notString, type = typeof str;
      if (type !== "string") {
        if (type === "object") {
          if (str === null) {
            throw new Error(INPUT_ERROR);
          } else if (ARRAY_BUFFER && str.constructor === ArrayBuffer) {
            str = new Uint8Array(str);
          } else if (!Array.isArray(str)) {
            if (!ARRAY_BUFFER || !ArrayBuffer.isView(str)) {
              throw new Error(INPUT_ERROR);
            }
          }
        } else {
          throw new Error(INPUT_ERROR);
        }
        notString = true;
      }
      var bytes = 0, length = str.length;
      if (notString) {
        bytes = length;
      } else {
        for (var i2 = 0; i2 < str.length; ++i2) {
          var code = str.charCodeAt(i2);
          if (code < 128) {
            bytes += 1;
          } else if (code < 2048) {
            bytes += 2;
          } else if (code < 55296 || code >= 57344) {
            bytes += 3;
          } else {
            code = 65536 + ((code & 1023) << 10 | str.charCodeAt(++i2) & 1023);
            bytes += 4;
          }
        }
      }
      bytes += this.encode(bytes * 8);
      this.update(str);
      return bytes;
    };
    Keccak.prototype.bytepad = function(strs, w) {
      var bytes = this.encode(w);
      for (var i2 = 0; i2 < strs.length; ++i2) {
        bytes += this.encodeString(strs[i2]);
      }
      var paddingBytes = w - bytes % w;
      var zeros = [];
      zeros.length = paddingBytes;
      this.update(zeros);
      return this;
    };
    Keccak.prototype.finalize = function() {
      if (this.finalized) {
        return;
      }
      this.finalized = true;
      var blocks = this.blocks, i2 = this.lastByteIndex, blockCount = this.blockCount, s = this.s;
      blocks[i2 >> 2] |= this.padding[i2 & 3];
      if (this.lastByteIndex === this.byteCount) {
        blocks[0] = blocks[blockCount];
        for (i2 = 1; i2 < blockCount + 1; ++i2) {
          blocks[i2] = 0;
        }
      }
      blocks[blockCount - 1] |= 2147483648;
      for (i2 = 0; i2 < blockCount; ++i2) {
        s[i2] ^= blocks[i2];
      }
      f(s);
    };
    Keccak.prototype.toString = Keccak.prototype.hex = function() {
      this.finalize();
      var blockCount = this.blockCount, s = this.s, outputBlocks = this.outputBlocks, extraBytes = this.extraBytes, i2 = 0, j2 = 0;
      var hex2 = "", block;
      while (j2 < outputBlocks) {
        for (i2 = 0; i2 < blockCount && j2 < outputBlocks; ++i2, ++j2) {
          block = s[i2];
          hex2 += HEX_CHARS[block >> 4 & 15] + HEX_CHARS[block & 15] + HEX_CHARS[block >> 12 & 15] + HEX_CHARS[block >> 8 & 15] + HEX_CHARS[block >> 20 & 15] + HEX_CHARS[block >> 16 & 15] + HEX_CHARS[block >> 28 & 15] + HEX_CHARS[block >> 24 & 15];
        }
        if (j2 % blockCount === 0) {
          f(s);
          i2 = 0;
        }
      }
      if (extraBytes) {
        block = s[i2];
        hex2 += HEX_CHARS[block >> 4 & 15] + HEX_CHARS[block & 15];
        if (extraBytes > 1) {
          hex2 += HEX_CHARS[block >> 12 & 15] + HEX_CHARS[block >> 8 & 15];
        }
        if (extraBytes > 2) {
          hex2 += HEX_CHARS[block >> 20 & 15] + HEX_CHARS[block >> 16 & 15];
        }
      }
      return hex2;
    };
    Keccak.prototype.arrayBuffer = function() {
      this.finalize();
      var blockCount = this.blockCount, s = this.s, outputBlocks = this.outputBlocks, extraBytes = this.extraBytes, i2 = 0, j2 = 0;
      var bytes = this.outputBits >> 3;
      var buffer;
      if (extraBytes) {
        buffer = new ArrayBuffer(outputBlocks + 1 << 2);
      } else {
        buffer = new ArrayBuffer(bytes);
      }
      var array = new Uint32Array(buffer);
      while (j2 < outputBlocks) {
        for (i2 = 0; i2 < blockCount && j2 < outputBlocks; ++i2, ++j2) {
          array[j2] = s[i2];
        }
        if (j2 % blockCount === 0) {
          f(s);
        }
      }
      if (extraBytes) {
        array[i2] = s[i2];
        buffer = buffer.slice(0, bytes);
      }
      return buffer;
    };
    Keccak.prototype.buffer = Keccak.prototype.arrayBuffer;
    Keccak.prototype.digest = Keccak.prototype.array = function() {
      this.finalize();
      var blockCount = this.blockCount, s = this.s, outputBlocks = this.outputBlocks, extraBytes = this.extraBytes, i2 = 0, j2 = 0;
      var array = [], offset, block;
      while (j2 < outputBlocks) {
        for (i2 = 0; i2 < blockCount && j2 < outputBlocks; ++i2, ++j2) {
          offset = j2 << 2;
          block = s[i2];
          array[offset] = block & 255;
          array[offset + 1] = block >> 8 & 255;
          array[offset + 2] = block >> 16 & 255;
          array[offset + 3] = block >> 24 & 255;
        }
        if (j2 % blockCount === 0) {
          f(s);
        }
      }
      if (extraBytes) {
        offset = j2 << 2;
        block = s[i2];
        array[offset] = block & 255;
        if (extraBytes > 1) {
          array[offset + 1] = block >> 8 & 255;
        }
        if (extraBytes > 2) {
          array[offset + 2] = block >> 16 & 255;
        }
      }
      return array;
    };
    function Kmac(bits3, padding, outputBits) {
      Keccak.call(this, bits3, padding, outputBits);
    }
    Kmac.prototype = new Keccak();
    Kmac.prototype.finalize = function() {
      this.encode(this.outputBits, true);
      return Keccak.prototype.finalize.call(this);
    };
    var f = function(s) {
      var h, l, n, c0, c1, c2, c3, c4, c5, c6, c7, c8, c9, b0, b1, b2, b3, b4, b5, b6, b7, b8, b9, b10, b11, b12, b13, b14, b15, b16, b17, b18, b19, b20, b21, b22, b23, b24, b25, b26, b27, b28, b29, b30, b31, b32, b33, b34, b35, b36, b37, b38, b39, b40, b41, b42, b43, b44, b45, b46, b47, b48, b49;
      for (n = 0; n < 48; n += 2) {
        c0 = s[0] ^ s[10] ^ s[20] ^ s[30] ^ s[40];
        c1 = s[1] ^ s[11] ^ s[21] ^ s[31] ^ s[41];
        c2 = s[2] ^ s[12] ^ s[22] ^ s[32] ^ s[42];
        c3 = s[3] ^ s[13] ^ s[23] ^ s[33] ^ s[43];
        c4 = s[4] ^ s[14] ^ s[24] ^ s[34] ^ s[44];
        c5 = s[5] ^ s[15] ^ s[25] ^ s[35] ^ s[45];
        c6 = s[6] ^ s[16] ^ s[26] ^ s[36] ^ s[46];
        c7 = s[7] ^ s[17] ^ s[27] ^ s[37] ^ s[47];
        c8 = s[8] ^ s[18] ^ s[28] ^ s[38] ^ s[48];
        c9 = s[9] ^ s[19] ^ s[29] ^ s[39] ^ s[49];
        h = c8 ^ (c2 << 1 | c3 >>> 31);
        l = c9 ^ (c3 << 1 | c2 >>> 31);
        s[0] ^= h;
        s[1] ^= l;
        s[10] ^= h;
        s[11] ^= l;
        s[20] ^= h;
        s[21] ^= l;
        s[30] ^= h;
        s[31] ^= l;
        s[40] ^= h;
        s[41] ^= l;
        h = c0 ^ (c4 << 1 | c5 >>> 31);
        l = c1 ^ (c5 << 1 | c4 >>> 31);
        s[2] ^= h;
        s[3] ^= l;
        s[12] ^= h;
        s[13] ^= l;
        s[22] ^= h;
        s[23] ^= l;
        s[32] ^= h;
        s[33] ^= l;
        s[42] ^= h;
        s[43] ^= l;
        h = c2 ^ (c6 << 1 | c7 >>> 31);
        l = c3 ^ (c7 << 1 | c6 >>> 31);
        s[4] ^= h;
        s[5] ^= l;
        s[14] ^= h;
        s[15] ^= l;
        s[24] ^= h;
        s[25] ^= l;
        s[34] ^= h;
        s[35] ^= l;
        s[44] ^= h;
        s[45] ^= l;
        h = c4 ^ (c8 << 1 | c9 >>> 31);
        l = c5 ^ (c9 << 1 | c8 >>> 31);
        s[6] ^= h;
        s[7] ^= l;
        s[16] ^= h;
        s[17] ^= l;
        s[26] ^= h;
        s[27] ^= l;
        s[36] ^= h;
        s[37] ^= l;
        s[46] ^= h;
        s[47] ^= l;
        h = c6 ^ (c0 << 1 | c1 >>> 31);
        l = c7 ^ (c1 << 1 | c0 >>> 31);
        s[8] ^= h;
        s[9] ^= l;
        s[18] ^= h;
        s[19] ^= l;
        s[28] ^= h;
        s[29] ^= l;
        s[38] ^= h;
        s[39] ^= l;
        s[48] ^= h;
        s[49] ^= l;
        b0 = s[0];
        b1 = s[1];
        b32 = s[11] << 4 | s[10] >>> 28;
        b33 = s[10] << 4 | s[11] >>> 28;
        b14 = s[20] << 3 | s[21] >>> 29;
        b15 = s[21] << 3 | s[20] >>> 29;
        b46 = s[31] << 9 | s[30] >>> 23;
        b47 = s[30] << 9 | s[31] >>> 23;
        b28 = s[40] << 18 | s[41] >>> 14;
        b29 = s[41] << 18 | s[40] >>> 14;
        b20 = s[2] << 1 | s[3] >>> 31;
        b21 = s[3] << 1 | s[2] >>> 31;
        b2 = s[13] << 12 | s[12] >>> 20;
        b3 = s[12] << 12 | s[13] >>> 20;
        b34 = s[22] << 10 | s[23] >>> 22;
        b35 = s[23] << 10 | s[22] >>> 22;
        b16 = s[33] << 13 | s[32] >>> 19;
        b17 = s[32] << 13 | s[33] >>> 19;
        b48 = s[42] << 2 | s[43] >>> 30;
        b49 = s[43] << 2 | s[42] >>> 30;
        b40 = s[5] << 30 | s[4] >>> 2;
        b41 = s[4] << 30 | s[5] >>> 2;
        b22 = s[14] << 6 | s[15] >>> 26;
        b23 = s[15] << 6 | s[14] >>> 26;
        b4 = s[25] << 11 | s[24] >>> 21;
        b5 = s[24] << 11 | s[25] >>> 21;
        b36 = s[34] << 15 | s[35] >>> 17;
        b37 = s[35] << 15 | s[34] >>> 17;
        b18 = s[45] << 29 | s[44] >>> 3;
        b19 = s[44] << 29 | s[45] >>> 3;
        b10 = s[6] << 28 | s[7] >>> 4;
        b11 = s[7] << 28 | s[6] >>> 4;
        b42 = s[17] << 23 | s[16] >>> 9;
        b43 = s[16] << 23 | s[17] >>> 9;
        b24 = s[26] << 25 | s[27] >>> 7;
        b25 = s[27] << 25 | s[26] >>> 7;
        b6 = s[36] << 21 | s[37] >>> 11;
        b7 = s[37] << 21 | s[36] >>> 11;
        b38 = s[47] << 24 | s[46] >>> 8;
        b39 = s[46] << 24 | s[47] >>> 8;
        b30 = s[8] << 27 | s[9] >>> 5;
        b31 = s[9] << 27 | s[8] >>> 5;
        b12 = s[18] << 20 | s[19] >>> 12;
        b13 = s[19] << 20 | s[18] >>> 12;
        b44 = s[29] << 7 | s[28] >>> 25;
        b45 = s[28] << 7 | s[29] >>> 25;
        b26 = s[38] << 8 | s[39] >>> 24;
        b27 = s[39] << 8 | s[38] >>> 24;
        b8 = s[48] << 14 | s[49] >>> 18;
        b9 = s[49] << 14 | s[48] >>> 18;
        s[0] = b0 ^ ~b2 & b4;
        s[1] = b1 ^ ~b3 & b5;
        s[10] = b10 ^ ~b12 & b14;
        s[11] = b11 ^ ~b13 & b15;
        s[20] = b20 ^ ~b22 & b24;
        s[21] = b21 ^ ~b23 & b25;
        s[30] = b30 ^ ~b32 & b34;
        s[31] = b31 ^ ~b33 & b35;
        s[40] = b40 ^ ~b42 & b44;
        s[41] = b41 ^ ~b43 & b45;
        s[2] = b2 ^ ~b4 & b6;
        s[3] = b3 ^ ~b5 & b7;
        s[12] = b12 ^ ~b14 & b16;
        s[13] = b13 ^ ~b15 & b17;
        s[22] = b22 ^ ~b24 & b26;
        s[23] = b23 ^ ~b25 & b27;
        s[32] = b32 ^ ~b34 & b36;
        s[33] = b33 ^ ~b35 & b37;
        s[42] = b42 ^ ~b44 & b46;
        s[43] = b43 ^ ~b45 & b47;
        s[4] = b4 ^ ~b6 & b8;
        s[5] = b5 ^ ~b7 & b9;
        s[14] = b14 ^ ~b16 & b18;
        s[15] = b15 ^ ~b17 & b19;
        s[24] = b24 ^ ~b26 & b28;
        s[25] = b25 ^ ~b27 & b29;
        s[34] = b34 ^ ~b36 & b38;
        s[35] = b35 ^ ~b37 & b39;
        s[44] = b44 ^ ~b46 & b48;
        s[45] = b45 ^ ~b47 & b49;
        s[6] = b6 ^ ~b8 & b0;
        s[7] = b7 ^ ~b9 & b1;
        s[16] = b16 ^ ~b18 & b10;
        s[17] = b17 ^ ~b19 & b11;
        s[26] = b26 ^ ~b28 & b20;
        s[27] = b27 ^ ~b29 & b21;
        s[36] = b36 ^ ~b38 & b30;
        s[37] = b37 ^ ~b39 & b31;
        s[46] = b46 ^ ~b48 & b40;
        s[47] = b47 ^ ~b49 & b41;
        s[8] = b8 ^ ~b0 & b2;
        s[9] = b9 ^ ~b1 & b3;
        s[18] = b18 ^ ~b10 & b12;
        s[19] = b19 ^ ~b11 & b13;
        s[28] = b28 ^ ~b20 & b22;
        s[29] = b29 ^ ~b21 & b23;
        s[38] = b38 ^ ~b30 & b32;
        s[39] = b39 ^ ~b31 & b33;
        s[48] = b48 ^ ~b40 & b42;
        s[49] = b49 ^ ~b41 & b43;
        s[0] ^= RC[n];
        s[1] ^= RC[n + 1];
      }
    };
    if (COMMON_JS) {
      module.exports = methods;
    } else {
      for (i = 0; i < methodNames.length; ++i) {
        root[methodNames[i]] = methods[methodNames[i]];
      }
    }
  })();
})(sha3);
var jsSha3 = sha3.exports;
var { keccak256 } = jsSha3;
var { stringifyBigInts: stringifyBigInts$1 } = utils;
var { unstringifyBigInts: unstringifyBigInts$5 } = utils;
var { unstringifyBigInts: unstringifyBigInts$4 } = utils;
var { unstringifyBigInts: unstringifyBigInts$3 } = utils;
var { stringifyBigInts: stringifyBigInts2 } = utils;
var { unstringifyBigInts: unstringifyBigInts$2 } = utils;
var { unstringifyBigInts: unstringifyBigInts$1 } = utils;
var { unstringifyBigInts: unstringifyBigInts2 } = utils;

// snarkjs_browser_entry.js
var fullProve = groth16.fullProve;
var prove = groth16.prove;
var verify = groth16.verify;
export {
  fullProve,
  prove,
  verify
};
/*! Bundled license information:

snarkjs/build/browser.esm.js:
  (**
   * [js-sha3]{@link https://github.com/emn178/js-sha3}
   *
   * @version 0.8.0
   * @author Chen, Yi-Cyuan [emn178@gmail.com]
   * @copyright Chen, Yi-Cyuan 2015-2018
   * @license MIT
   *)
*/

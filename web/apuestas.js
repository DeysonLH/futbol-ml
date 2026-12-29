// Reglas del simulador: cuánto paga un cupón y si se cumplió. Sin pantalla ni almacenamiento, para poder probarlas.
// Una «pata» es una selección: { m: partido, g: grupo, i: posición en el grupo, n: texto, c: cuota, ... }
// El dinero se maneja en céntimos enteros.

export const MAX_SALDO = 50000_00, MAX_PATAS = 30, MAX_POR_PARTIDO = 13;
const MARGEN = .94;      // lo que descuenta una casa cuando no hay cuota publicada
const TOPE = 5000;

const DE_JUGADOR = { gol: [1, 1], gol2: [1, 2], asis: [2, 1], tiros1: [3, 1], tiros2: [3, 2], tiros3: [3, 3], arco1: [4, 1], arco2: [4, 2], tarjeta: [5, 1] };
const suma = x => x && x[0] + x[1];

export const cuotaEstimada = p => Math.min(TOPE, Math.max(1.01, corta(MARGEN / Math.max(p, .0002))));
const corta = x => Math.floor(x * 100 + 1e-6) / 100;
export const clave = p => `${p.m}|${p.j ? 'j' + p.j : ''}${p.g}|${p.i}`;

// Devuelve 'si', 'no', 'nula' (se devuelve) o null (falta el dato).
// r = { goles: [local, visita], goles1, corners, tarjetas, tiros, arco, jug: { id: [min, goles, asis, tiros, arco, tarjetas, atajadas] } }
export function evaluar(p, r) {
  const ya = x => (x ? 'si' : 'no'), g = p.g, i = p.i;
  if (p.j) {
    if (!r.jug) return null;
    const d = r.jug[p.j];
    if (!d) return 'nula';                       // no jugó
    if (g.startsWith('atajadas')) return linea(p, d[6]);
    const [k, n] = DE_JUGADOR[g];
    return ya(d[k] >= n);
  }
  if (g === 'resultado-1t' || g === 'goles-1t' || g === 'ambos-1t' || g === 'descanso-final') {
    if (!r.goles1 || (g === 'descanso-final' && !r.goles)) return null;
    const [a, b] = r.goles1, q = signo(a - b);
    if (g === 'resultado-1t') return ya(q === i);
    if (g === 'goles-1t') return linea(p, a + b);
    if (g === 'ambos-1t') return ya((a > 0 && b > 0) === (i === 0));
    return ya(q * 3 + signo(r.goles[0] - r.goles[1]) === i);
  }
  const meta = ['corners', 'tarjetas', 'tiros', 'arco'].find(m => g === m || g === m + '-local' || g === m + '-visita');
  if (meta) {
    const v = r[meta];
    return v ? linea(p, g.endsWith('-local') ? v[0] : g.endsWith('-visita') ? v[1] : suma(v)) : null;
  }
  if (g === 'ambos-tarjeta') return r.tarjetas ? ya((r.tarjetas[0] > 0 && r.tarjetas[1] > 0) === (i === 0)) : null;
  if (!r.goles) return null;
  const [a, b] = r.goles, q = signo(a - b);
  switch (g) {
    case 'resultado': return ya(q === i);
    case 'doble': return ya([q !== 2, q !== 1, q !== 0][i]);
    case 'ambos': return ya((a > 0 && b > 0) === (i === 0));
    case 'sin-empate': return q === 1 ? 'nula' : ya(q === (i ? 2 : 0));
    case 'ambos-o-goles': return ya(((a > 0 && b > 0) || a + b > 2) === (i === 0));
    case 'goles': return linea(p, a + b);
    case 'goles-local': return linea(p, a);
    case 'goles-visita': return linea(p, b);
    case 'marcador': return ya(p.n === `${a} - ${b}`);
    case 'handicap': return ya(signo(a + [-2, -1, 1, 2][Math.floor(i / 3)] - b) === i % 3);
    default: return null;
  }
}
const signo = d => (d > 0 ? 0 : d === 0 ? 1 : 2);  // 0 local, 1 empate, 2 visita: el orden de la app
function linea(p, valor) {
  const x = parseFloat(p.n.match(/[\d.]+$/)[0]);
  return (p.n.startsWith('Más') ? valor > x : valor < x) ? 'si' : 'no';
}
export const sePuedeJugar = g => g !== 'corners-1t';  // casi ninguna fuente publica los córners por tiempo
const esDeGoles = p => !p.j && !/^(corners|tarjetas|tiros|arco|ambos-tarjeta)/.test(p.g);

// ---------- Bet Builder ----------
// «Gana el City» y «más de 1.5 goles» se ayudan entre sí: multiplicar sus cuotas pagaría de más.
// Se recorren todos los marcadores por tiempo y se ve cuánto cambia la probabilidad de que ocurran juntas.
const N = 7, memoria = new Map();
function marcadores(l, v, t) {
  const k = `${l}|${v}|${t}`;
  if (!memoria.has(k)) {
    const po = m => { const f = [Math.exp(-m)]; for (let n = 1; n < N; n++) f.push(f[n - 1] * m / n); return f; };
    const [a, b, c, d] = [l * t, v * t, l * (1 - t), v * (1 - t)].map(po), s = [];
    for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) for (let x = 0; x < N; x++) for (let y = 0; y < N; y++) {
      s.push([a[i] * b[j] * c[x] * d[y], { goles: [i + x, j + y], goles1: [i, j] }]);
    }
    memoria.set(k, s);
  }
  return memoria.get(k);
}
export const probabilidadGoles = p => marcadores(p.e[0], p.e[1], p.t || .45).reduce((t, [q, r]) => t + (evaluar(p, r) === 'si' ? q : 0), 0);
export function relacion(patas) {
  const de = patas.filter(esDeGoles);
  if (de.length < 2) return 1;
  const solas = de.map(() => 0);
  let juntas = 0;
  for (const [p, r] of marcadores(de[0].e[0], de[0].e[1], de[0].t || .45)) {
    let todas = true;
    de.forEach((x, k) => { if (evaluar(x, r) !== 'no') solas[k] += p; else todas = false; });
    if (todas) juntas += p;
  }
  return juntas < 1e-9 ? 0 : juntas / solas.reduce((a, b) => a * b, 1);
}
// Dos selecciones del mismo mercado que se excluyen, como «local» y «visita» o «más de 9.5» y «menos de 8.5».
export function chocan(a, b) {
  if (a.m !== b.m || a.g !== b.g || a.j !== b.j || a.i === b.i) return false;
  if (a.g === 'ambos-tarjeta') return true;
  const l = [a, b].map(p => p.n.match(/^(Más|Menos) de ([\d.]+)$/));
  if (l[0] && l[1]) {
    if (l[0][1] === l[1][1]) return false;
    const [mas, menos] = l[0][1] === 'Más' ? l : [l[1], l[0]];
    return +mas[2] >= +menos[2];
  }
  return !relacion([a, b]);
}
// Cuota de varias selecciones del mismo partido; 0 si no pueden cumplirse a la vez.
export function cuotaPartido(patas) {
  if (!patas.length) return 1;
  if (patas.length === 1) return patas[0].c;
  const rel = relacion(patas);
  if (!rel) return 0;
  const alta = Math.max(...patas.map(p => p.c));    // juntar condiciones nunca paga menos que la más difícil
  // Como en una casa real: nunca más que multiplicar, y con un margen extra por combinar
  const cuota = patas.reduce((c, p) => c * p.c, 1) / Math.max(1, rel) * MARGEN;
  return Math.min(TOPE, Math.max(alta, corta(cuota)));
}
const porPartido = patas => Object.values(Object.groupBy ? Object.groupBy(patas, p => p.m) : patas.reduce((o, p) => ((o[p.m] ??= []).push(p), o), {}));
export const cuotaTotal = patas => Math.min(TOPE, corta(porPartido(patas).reduce((c, g) => c * cuotaPartido(g), 1)));
export const probabilidad = patas => porPartido(patas).reduce((c, g) => c * Math.min(...g.map(p => p.p), g.reduce((x, p) => x * p.p, 1) * relacion(g)), 1);
export const premio = (monto, cuota) => Math.round(monto * cuota);

// ---------- resolución ----------
// resultados: { "local|visita": { f: fecha, ... } }. Cada pareja local-visita se juega una vez por temporada.
export function resolver(cupon, resultados, ahora = Date.now()) {
  if (cupon.estado !== 'pendiente') return cupon;
  const patas = cupon.patas.map(p => {
    const r = resultados[`${p.l}|${p.v}`];
    if (!r || Date.parse(r.f + 'T23:59:59Z') < cupon.fecha - 864e5) return p;  // aún no hay resultado, o es de otra temporada
    let s = evaluar(p, r);
    if (s === null && ahora - Date.parse(r.f) > 7 * 864e5) s = 'nula';  // el dato nunca llegó
    return s ? { ...p, s, m2: r.goles } : { ...p, m2: r.goles };
  });
  const c = { ...cupon, patas };
  if (patas.some(p => p.s === 'no')) return { ...c, estado: 'perdido', pago: 0, cerrado: ahora };
  if (patas.some(p => !p.s)) return c;
  const vivas = patas.filter(p => p.s === 'si');
  if (!vivas.length) return { ...c, estado: 'anulado', pago: cupon.monto, cerrado: ahora };
  const cuota = vivas.length === patas.length ? cupon.cuota : cuotaTotal(vivas);
  return { ...c, estado: 'ganado', cuota, pago: premio(cupon.monto, cuota), cerrado: ahora };
}

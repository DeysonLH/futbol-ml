// node --test tests/web
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import test from 'node:test';
import * as A from '../../web/apuestas.js';

const leer = f => JSON.parse(readFileSync(new URL('../../web/datos/' + f, import.meta.url)));
const pata = (g, i, n = '', x = {}) => ({ m: 'a', l: 'x', v: 'y', ini: '2026-12-29T20:00:00Z', g, i, n, c: 2, p: .5, e: [1.1, 2], t: .45, ...x });
const R = { f: '2026-12-29', goles: [2, 1], goles1: [0, 1], corners: [6, 3], tarjetas: [2, 0], tiros: [14, 9], arco: [5, 4], jug: { 7: [90, 1, 0, 3, 1, 1, 0], 9: [90, 0, 0, 0, 0, 0, 3] } };

test('decide cada mercado', () => {
  const casos = [
    ['resultado', 0, '', 'si'], ['resultado', 2, '', 'no'], ['doble', 0, '', 'si'], ['doble', 2, '', 'no'], ['ambos', 0, '', 'si'],
    ['sin-empate', 0, '', 'si'], ['goles', 0, 'Más de 2.5', 'si'], ['goles', 1, 'Menos de 2.5', 'no'], ['goles-visita', 0, 'Más de 1.5', 'no'],
    ['marcador', 0, '2 - 1', 'si'], ['handicap', 4, '', 'si'], ['handicap', 3, '', 'no'], ['resultado-1t', 2, '', 'si'], ['goles-1t', 0, 'Más de 0.5', 'si'],
    ['ambos-1t', 0, '', 'no'], ['descanso-final', 6, '', 'si'], ['corners', 0, 'Más de 9.5', 'no'], ['corners-local', 0, 'Más de 5.5', 'si'],
    ['ambos-tarjeta', 1, '', 'si'], ['tiros', 0, 'Más de 22.5', 'si'], ['arco-visita', 0, 'Más de 4.5', 'no'], ['ambos-o-goles', 0, '', 'si'],
  ];
  for (const [g, i, n, s] of casos) assert.equal(A.evaluar(pata(g, i, n), R), s, g + i + n);
  assert.equal(A.evaluar(pata('sin-empate', 0), { goles: [1, 1] }), 'nula');
});
test('decide jugadores y anula a quien no jugó', () => {
  assert.equal(A.evaluar(pata('gol', 0, '', { j: 7 }), R), 'si');
  assert.equal(A.evaluar(pata('arco2', 0, '', { j: 7 }), R), 'no');
  assert.equal(A.evaluar(pata('atajadas-local', 0, 'Más de 2.5', { j: 9 }), R), 'si');
  assert.equal(A.evaluar(pata('gol', 0, '', { j: 99 }), R), 'nula');
  assert.equal(A.evaluar(pata('gol', 0, '', { j: 7 }), { goles: [1, 0], jug: null }), null);
});
test('el Bet Builder paga menos que multiplicar cuando una ayuda a la otra', () => {
  const a = pata('resultado', 0, '', { c: 5 }), b = pata('goles', 2, 'Más de 1.5', { c: 1.2 });
  assert.equal(A.cuotaPartido([a, b]), 5.64);  // una casa real pagaba 5.60 por estas mismas dos selecciones
  const city = pata('resultado', 2, '', { c: 1.65 });
  assert.ok(A.cuotaPartido([city, b]) < 1.65 * 1.2 * .94);  // se ayudan: paga todavía menos
  assert.equal(A.cuotaPartido([pata('resultado', 0), pata('resultado', 2)]), 0);
  assert.equal(A.cuotaPartido([a, pata('doble', 0, '', { c: 2.2 })]), 5);
});
test('reconoce las selecciones que se excluyen', () => {
  const mas = n => pata('corners', n * 2, `Más de ${n}`), menos = n => pata('corners', n * 2 + 1, `Menos de ${n}`);
  assert.ok(A.chocan(mas(9.5), menos(9.5)) && A.chocan(menos(8.5), mas(9.5)));
  assert.ok(!A.chocan(mas(8.5), menos(10.5)) && !A.chocan(mas(8.5), mas(9.5)));
  assert.ok(A.chocan(pata('resultado', 0), pata('resultado', 2)) && !A.chocan(pata('doble', 0), pata('doble', 1)));
  assert.ok(A.chocan(pata('ambos-tarjeta', 0, 'Sí'), pata('ambos-tarjeta', 1, 'No')));
  assert.ok(!A.chocan(pata('gol', 0, '', { j: 7 }), pata('gol', 0, '', { j: 9 })));
});
test('partidos distintos se multiplican', () => {
  assert.equal(A.cuotaTotal([pata('resultado', 0, '', { c: 1.5 }), pata('resultado', 0, '', { m: 'b', c: 2.1 })]), 3.15);
});
test('resuelve ganado, perdido, pendiente y anulado', () => {
  const cupon = patas => ({ estado: 'pendiente', monto: 1000, cuota: A.cuotaTotal(patas), patas, fecha: Date.parse('2026-12-29T10:00:00Z') });
  const ahora = Date.parse('2026-12-30T12:00:00Z'), ver = (p, r = { 'x|y': R }) => A.resolver(cupon(p), r, ahora);
  assert.deepEqual([ver([pata('resultado', 0)]).estado, ver([pata('resultado', 0)]).pago], ['ganado', 2000]);
  assert.equal(ver([pata('resultado', 1)]).estado, 'perdido');
  assert.equal(ver([pata('resultado', 0)], {}).estado, 'pendiente');
  assert.equal(ver([pata('gol', 0, '', { j: 99 })]).pago, 1000);
  const mixto = ver([pata('resultado', 0, '', { c: 3 }), pata('gol', 0, '', { j: 99, c: 4 })]);
  assert.deepEqual([mixto.estado, mixto.cuota, mixto.pago], ['ganado', 3, 3000]);
  const otro = pata('resultado', 0, '', { m: 'b', l: 'q', v: 'w' });
  assert.equal(ver([pata('resultado', 0), otro]).estado, 'pendiente');
  assert.equal(ver([pata('resultado', 1), otro]).estado, 'perdido');
  const sinDato = { 'x|y': { ...R, goles1: null } };
  assert.equal(ver([pata('goles-1t', 0, 'Más de 0.5')], sinDato).estado, 'pendiente');
  assert.equal(A.resolver(cupon([pata('goles-1t', 0, 'Más de 0.5')]), sinDato, ahora + 10 * 864e5).estado, 'anulado');
});
test('todas las selecciones publicadas se pueden decidir con partidos reales', () => {
  const reales = Object.values(leer('resultados.json')).filter(r => r.goles1).slice(0, 40);
  let n = 0;
  for (const f of readdirSync(new URL('../../web/datos/partidos', import.meta.url)).slice(0, 12)) {
    for (const g of leer('partidos/' + f).grupos.filter(g => A.sePuedeJugar(g.id) && !g.jug)) {
      for (const r of reales) {
        const s = g.filas.map((x, i) => A.evaluar(pata(g.id, i, x.n), r));
        assert.ok(s.every(Boolean), g.id);
        if (/^(resultado|ambos|descanso|sin-empate)/.test(g.id)) assert.ok(s.filter(x => x === 'si').length === (s.includes('nula') ? 0 : 1), g.id);
        if (g.id === 'doble') assert.equal(s.filter(x => x === 'si').length, 2);
        if (g.filas[0].n.startsWith('Más')) for (let i = 0; i < s.length; i += 2) assert.notEqual(s[i], s[i + 1]);
        n += s.length;
      }
    }
  }
  assert.ok(n > 10000);
});
test('las probabilidades del simulador coinciden con las de Python', () => {
  const f = leer('partidos/' + readdirSync(new URL('../../web/datos/partidos', import.meta.url))[0]), t = leer('app.json').primer_tiempo;
  let n = 0;
  for (const g of f.grupos.filter(g => ['resultado', 'goles', 'doble', 'ambos', 'handicap', 'descanso-final', 'goles-1t', 'goles-local'].includes(g.id))) {
    g.filas.forEach((x, i) => {
      const js = A.probabilidadGoles(pata(g.id, i, x.n, { e: f.g, t }));
      assert.ok(Math.abs(js - x.p) < .025, `${g.id} ${x.n}: ${js} y ${x.p}`);
      n++;
    });
  }
  assert.ok(n > 40);
});

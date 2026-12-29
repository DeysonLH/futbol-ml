// Simulador con dinero ficticio. Todo se guarda en este dispositivo: no hay cuentas ni pagos.
import * as A from './apuestas.js';

const LLAVE = 'futbol-ml-simulador';
const inicio = () => ({ saldo: 0, puesto: 0, patas: [], modo: 'simples', separar: {}, montos: {}, cupones: [], guardados: [] });
let e = inicio(), h, dibujado = '', aviso;
const S = c => 'S/ ' + (c / 100).toLocaleString('es-PE', { minimumFractionDigits: c % 100 ? 2 : 0, maximumFractionDigits: 2 });
const $ = id => document.getElementById(id);
const x = c => c.toFixed(2);
const una = (n, s, p) => `${n} ${n === 1 ? s : p}`;

function leer() { try { e = { ...inicio(), ...JSON.parse(localStorage.getItem(LLAVE)) }; } catch { /* sin almacenamiento */ } }
function guardar() { try { localStorage.setItem(LLAVE, JSON.stringify(e)); } catch { decir('No hay espacio para guardar. Tus cupones se perderán al cerrar.'); } }
function decir(t) { const a = $('aviso'); a.textContent = t; if (a.matches(':popover-open')) a.hidePopover(); a.showPopover(); clearTimeout(aviso); aviso = setTimeout(() => a.hidePopover(), 3600); }
const empezo = p => new Date(p.ini) <= new Date();

// ---------- botones de cuota en los mercados ----------
export const cuota = f => f.c || A.cuotaEstimada(f.p);
const enCupon = k => e.patas.some(p => A.clave(p) === k);
export function boton(partido, g, i, fila, clase, dentro) {
  if (!A.sePuedeJugar(g.id)) return `<div class="${clase}">${dentro}</div>`;
  const p = pata(partido, g, i, fila), k = A.clave(p);
  return `<button class="${clase}" data-pata="${h.esc(JSON.stringify(p))}" data-k="${h.esc(k)}" aria-pressed="${enCupon(k)}">${dentro}</button>`;
}
// Selección de un jugador: j trae su id y su nombre
export function botonJugador(partido, j, k, etiqueta, clase, dentro) {
  return boton(partido, { id: k, nombre: etiqueta, jug: j.id }, 0, { n: j.n, p: j.p[k] }, clase, dentro);
}
function pata(f, g, i, fila) {
  return { m: f.id, l: f.l, v: f.v, ini: f.inicio, e: f.g, t: h.app().primer_tiempo, g: g.id, i, gn: g.nombre, n: fila.n, p: fila.p, c: cuota(fila), est: !fila.c, ...(g.jug ? { j: g.jug } : {}) };
}
function alternar(p) {
  const k = A.clave(p);
  if (enCupon(k)) { quitar(k); return; }
  if (empezo(p)) { decir('Ese partido ya empezó.'); return; }
  // Si se excluye con otra del mismo mercado, la nueva la reemplaza
  const resto = e.patas.filter(q => !A.chocan(q, p)), delPartido = resto.filter(q => q.m === p.m);
  if (resto.length >= A.MAX_PATAS) { decir(`Máximo ${A.MAX_PATAS} selecciones por cupón.`); return; }
  if (delPartido.length >= A.MAX_POR_PARTIDO) { decir(`Máximo ${A.MAX_POR_PARTIDO} selecciones por partido.`); return; }
  e.patas = [...resto, p];
  if (delPartido.length && !e.separar[p.m] && !A.cuotaPartido([...delPartido, p])) { e.separar[p.m] = true; decir('Esas selecciones no pueden cumplirse juntas: van separadas.'); }
  tras();
}
function quitar(k) { e.patas = e.patas.filter(p => A.clave(p) !== k); delete e.montos[k]; tras(); }
function tras() {
  if (!e.patas.length) { e.montos = {}; e.separar = {}; }
  guardar(); pintarBarra();
  document.querySelectorAll('[data-k]').forEach(b => b.setAttribute('aria-pressed', enCupon(b.dataset.k)));
  if ($('hoja').open && dibujado === 'cupon') verCupon();
}

// ---------- cálculo del cupón ----------
const agrupar = () => { const o = new Map(); for (const p of e.patas) o.set(p.m, [...(o.get(p.m) || []), p]); return [...o.values()]; };
// Cada apuesta que saldría del cupón tal como está
function apuestas() {
  if (e.modo === 'combinada') return e.patas.length > 1 ? [{ k: 'combinada', patas: e.patas, tipo: 'Combinada' }] : [];
  return agrupar().flatMap(g => g.length > 1 && !e.separar[g[0].m] ? [{ k: 'bb' + g[0].m, patas: g, tipo: 'Bet Builder' }] : g.map(p => ({ k: A.clave(p), patas: [p], tipo: 'Simple' })));
}
const leerMonto = v => Math.max(0, Math.round((parseFloat(String(v ?? '').replace(',', '.')) || 0) * 100));
function cuentas() {
  const l = apuestas().map(a => ({ ...a, cuota: A.cuotaTotal(a.patas), monto: leerMonto(e.montos[a.k]) }));
  const total = l.reduce((t, a) => t + a.monto, 0), gana = l.reduce((t, a) => t + (a.monto ? A.premio(a.monto, a.cuota) : 0), 0);
  let error = '';
  if (e.modo === 'combinada' && l[0] && l[0].cuota === 0) error = 'Hay selecciones que no pueden cumplirse juntas.';
  else if (e.patas.some(empezo)) error = 'Quita los partidos que ya empezaron.';
  else if (l.some(a => a.monto && a.monto < 100)) error = 'El mínimo es S/ 1 por apuesta.';
  else if (total > e.saldo) error = e.saldo ? `Te falta saldo: tienes ${S(e.saldo)}.` : 'Primero pon saldo ficticio.';
  return { l, total, gana, error };
}

// ---------- hoja: cupón ----------
function abrir(que, pintar) {
  dibujado = que; pintar();
  const d = $('hoja');
  if (!d.open) d.showModal();
}
const cerrar = () => $('hoja').close();
const basura = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 7h14M10 7V4.5h4V7M7 7l.8 12.5h8.4L17 7M10.2 10.5v6M13.8 10.5v6"/></svg>';
const filaPata = p => `<li><div><b>${h.esc(p.n)}</b><span>${h.esc(p.gn)}</span></div><span class="n cuota">${x(p.c)}${p.est ? '<small>est.</small>' : ''}</span><button class="icono" data-quitar="${h.esc(A.clave(p))}" aria-label="Quitar ${h.esc(p.n)}">${basura}</button></li>`;
const duelo = p => `<span class="duo">${h.escudo(p.l, 18)}${h.esc(h.club(p.l).nombre)} – ${h.escudo(p.v, 18)}${h.esc(h.club(p.v).nombre)}</span>`;
function campo(a) {
  return `<div class="monto"><label><span>S/</span><input inputmode="decimal" autocomplete="off" data-monto="${h.esc(a.k)}" value="${h.esc(e.montos[a.k] ?? '')}" placeholder="0.00" aria-label="Monto"></label>${[5, 20, 100].map(n => `<button data-sumar="${n}" data-a="${h.esc(a.k)}">+${n}</button>`).join('')}<button data-sumar="max" data-a="${h.esc(a.k)}">Máx</button></div>`;
}
function verCupon() {
  const c = cuentas(), g = agrupar(), n = e.patas.length;
  const cab = `<header class="hoja-cab"><h2>Cupón <span class="n suave">${n}/${A.MAX_PATAS}</span></h2><button class="texto" data-ver="cupones">Mis cupones</button><button class="icono" data-cerrar aria-label="Cerrar">✕</button></header>`;
  if (!n) { $('hoja-dentro').innerHTML = cab + '<div class="vacio corto"><p>Tu cupón está vacío.<br>Entra a un partido y toca una cuota en Mercados o Jugadores.</p></div>'; return; }
  const combinada = e.modo === 'combinada';
  $('hoja-dentro').innerHTML = `${cab}<div class="acciones"><button data-vaciar>Vaciar</button><button data-guardar>Guardar cupón</button></div>
  <div class="segmento"><button data-modo="simples" aria-pressed="${!combinada}">Simples</button><button data-modo="combinada" aria-pressed="${combinada}" ${n < 2 ? 'disabled' : ''}>Combinada</button></div>
  <div class="tramo">${g.map(ps => {
    const m = ps[0].m, bb = ps.length > 1, junta = bb && (combinada || !e.separar[m]), mia = c.l.filter(a => a.patas[0].m === m);
    const cu = junta ? A.cuotaPartido(ps) : 0;
    return `<section class="boleta"><div class="boleta-cab">${duelo(ps[0])}${junta ? `<b class="n">${cu ? x(cu) : '–'}</b>` : ''}</div>
      ${bb && !combinada ? `<label class="llave">Bet Builder<input type="checkbox" data-separar="${m}" ${e.separar[m] ? '' : 'checked'}></label>` : ''}
      ${junta || !bb ? `<ul class="patas ${junta ? 'unidas' : ''}">${ps.map(filaPata).join('')}</ul>${combinada ? '' : campo(mia[0])}` : ps.map(p => `<ul class="patas">${filaPata(p)}</ul>${campo(c.l.find(a => a.k === A.clave(p)))}`).join('')}</section>`;
  }).join('')}</div>
  <footer class="hoja-pie">${combinada && c.l[0] ? `<div class="total"><span>Cuota total</span><b class="n">${c.l[0].cuota ? x(c.l[0].cuota) : '–'}</b></div>${campo(c.l[0])}` : ''}<div id="cuentas">${pieCuentas(c)}</div></footer>`;
}
function pieCuentas(c) {
  const q = c.l.filter(a => a.monto).map(a => A.probabilidad(a.patas));
  return `<div class="total"><span>Si aciertas, cobras</span><b class="n">${S(c.gana)}</b></div>${q.length === 1 ? `<div class="total chico suave"><span>El modelo le da</span><span class="n">${h.pc(q[0])}</span></div>` : ''}
  ${c.error && (c.total || e.saldo === 0) ? `<p class="falta">${c.error}</p>` : ''}
  ${e.saldo === 0 ? '<button class="boton" data-ver="saldo">Poner saldo ficticio</button>' : `<button class="boton" data-apostar ${!c.total || c.error ? 'disabled' : ''}>Apostar ${c.total ? S(c.total) : ''}</button>`}`;
}
function apostar() {
  const c = cuentas();
  if (!c.total || c.error) return;
  const ahora = Date.now(), nuevos = c.l.filter(a => a.monto).map((a, i) => ({ id: `${ahora}-${i}`, fecha: ahora, tipo: a.tipo, monto: a.monto, cuota: a.cuota, q: A.probabilidad(a.patas), patas: a.patas, estado: 'pendiente' }));
  e.saldo -= c.total; e.cupones = [...nuevos, ...e.cupones];
  const hechas = new Set(nuevos.flatMap(n => n.patas.map(A.clave)));
  e.patas = e.patas.filter(p => !hechas.has(A.clave(p))); e.montos = {};
  tras(); refrescarSaldo();
  decir(`Apuesta de prueba registrada: ${S(c.total)}.`);
  if (!e.patas.length) cerrar();
}

// ---------- hoja: saldo ----------
const LIMITE = 'De 0 a 50 000 soles. No es dinero real.';
function verSaldo() {
  $('hoja-dentro').innerHTML = `<header class="hoja-cab"><h2>Saldo ficticio</h2><button class="texto" data-ver="cupones">Mis cupones</button><button class="icono" data-cerrar aria-label="Cerrar">✕</button></header>
  <form id="poner"><label class="grande"><span>S/</span><input id="nuevo-saldo" inputmode="numeric" autocomplete="off" maxlength="6" placeholder="0" value="${e.saldo ? Math.floor(e.saldo / 100) : ''}" aria-describedby="limite"></label>
  <p id="limite" class="suave chico centro">${LIMITE}</p>
  <div class="rapidos">${[100, 500, 1000, 10000, 50000].map(n => `<button type="button" data-rapido="${n}">${n.toLocaleString('es-PE')}</button>`).join('')}</div>
  <button class="boton">Guardar saldo</button></form>${e.cupones.length ? '<p class="nota">Cambiar el saldo no borra tus cupones.</p>' : ''}`;
}
function ponerSaldo(v) {
  const n = Number(String(v).replace(/\D/g, '') || 0) * 100;
  if (n > A.MAX_SALDO) { $('limite').textContent = 'El máximo es 50 000 soles.'; $('limite').classList.add('falta'); return; }
  e.saldo = n; guardar(); refrescarSaldo(); cerrar();
  decir(n ? `Listo: tienes ${S(n)} ficticios.` : 'Saldo en cero.');
}

// ---------- página: mis cupones ----------
let filtro = 'pendiente';
const TITULO = { pendiente: 'Por jugar', ganado: 'Ganado', perdido: 'Perdido', anulado: 'Devuelto' };
export function verCupones() {
  const cerrados = e.cupones.filter(c => c.estado === 'ganado' || c.estado === 'perdido'), ganados = cerrados.filter(c => c.estado === 'ganado');
  const puesto = cerrados.reduce((t, c) => t + c.monto, 0), cobrado = cerrados.reduce((t, c) => t + (c.pago || 0), 0), neto = cobrado - puesto;
  const juego = e.cupones.filter(c => c.estado === 'pendiente').reduce((t, c) => t + c.monto, 0), espera = cerrados.reduce((t, c) => t + c.q, 0);
  const lista = filtro === 'guardados' ? e.guardados : e.cupones.filter(c => (filtro === 'pendiente') === (c.estado === 'pendiente'));
  return `<header class="titulo"><h1>Mis cupones</h1></header>
  <div class="cifras"><button class="carta" data-ver="saldo"><b class="n">${S(e.saldo)}</b><span class="suave chico">Saldo, toca para cambiar</span></button><div class="carta"><b class="n">${S(juego)}</b><span class="suave chico">En juego</span></div>
  <div class="carta"><b class="n ${neto > 0 ? 'mas' : neto < 0 ? 'menos' : ''}">${neto > 0 ? '+' : neto < 0 ? '−' : ''}${S(Math.abs(neto))}</b><span class="suave chico">Ganancia o pérdida</span></div><div class="carta"><b class="n">${ganados.length} de ${cerrados.length}</b><span class="suave chico">Cupones acertados${cerrados.length ? `; el modelo esperaba ${espera.toFixed(1)}` : ''}</span></div></div>
  <div class="segmento">${[['pendiente', 'Abiertos'], ['cerrados', 'Resueltos'], ['guardados', 'Guardados']].map(([k, t]) => `<button data-filtro="${k}" aria-pressed="${filtro === k}">${t}</button>`).join('')}</div>
  ${lista.length ? lista.map(filtro === 'guardados' ? tarjetaGuardada : tarjeta).join('') : `<div class="vacio corto"><p>${{ pendiente: 'No tienes apuestas abiertas.', cerrados: 'Aquí verás qué cupones salieron.', guardados: 'Guarda un cupón para apostarlo después.' }[filtro]}</p></div>`}
  <p class="nota">Se resuelven solos con el resultado real, cuando la app recibe los datos: normalmente la madrugada siguiente. Las cuotas marcadas «est.» no vienen de una casa; se calculan con la probabilidad del modelo menos un margen de 6 %. Si un jugador no participa, su selección se anula.</p>
  ${e.cupones.length || e.guardados.length || e.saldo ? '<button class="texto peligro" data-borrar>Borrar todo y empezar de cero</button>' : ''}`;
}
const marca = p => p.s ? { si: '<i class="ok" title="Acertó">✓</i>', no: '<i class="mal" title="Falló">✕</i>', nula: '<i title="Anulada">–</i>' }[p.s] : '<i title="Por jugar">·</i>';
const lineas = patas => `<ul class="patas vista">${patas.map(p => `<li>${marca(p)}<div><b>${h.esc(p.n)}</b><span>${h.esc(p.gn)}, ${h.esc(h.club(p.l).nombre)} – ${h.esc(h.club(p.v).nombre)}${p.m2 ? ` <b class="n">${p.m2.join(' - ')}</b>` : `, ${h.cuando(p.ini)}`}</span></div><span class="n cuota">${x(p.c)}</span></li>`).join('')}</ul>`;
function tarjeta(c) {
  const libre = c.estado === 'pendiente' && !c.patas.some(empezo);
  return `<article class="carta cupon"><div class="boleta-cab"><span><b>${c.tipo}</b> <span class="suave chico">${h.cuando(new Date(c.fecha).toISOString())}</span></span><span class="estado ${c.estado}">${c.estado === 'pendiente' && c.patas.some(empezo) ? 'Esperando resultado' : TITULO[c.estado]}</span></div>${lineas(c.patas)}
  <div class="total"><span>${S(c.monto)} a ${x(c.cuota)}</span><b class="n">${c.estado === 'pendiente' ? 'Cobrarías ' + S(A.premio(c.monto, c.cuota)) : c.estado === 'perdido' ? S(0) : S(c.pago)}</b></div>${libre ? `<button class="texto" data-cancelar="${c.id}">Cancelar y recuperar el monto</button>` : ''}</article>`;
}
const tarjetaGuardada = c => `<article class="carta cupon"><div class="boleta-cab"><b>${una(c.patas.length, 'selección', 'selecciones')}</b><span class="n">${x(A.cuotaTotal(c.patas)) === '0.00' ? '' : x(A.cuotaTotal(c.patas))}</span></div>${lineas(c.patas)}<div class="acciones"><button data-usar="${c.id}">Pasar al cupón</button><button data-olvidar="${c.id}">Eliminar</button></div></article>`;

// ---------- piezas fijas ----------
function refrescarSaldo() {
  $('dinero').innerHTML = `<span class="n">${S(e.saldo)}</span>`;
  $('dinero').setAttribute('aria-label', `Saldo ficticio: ${S(e.saldo)}. Tocar para cambiarlo`);
  if (h.pagina() === 'cupones') h.repintar();
}
function pintarBarra() {
  const n = e.patas.length, b = $('barra-cupon');
  b.hidden = !n;
  if (n) { const c = apuestas(); b.innerHTML = `<span class="cuenta n">${n}</span><span>Cupón</span><b class="n">${c.length === 1 ? x(A.cuotaTotal(c[0].patas)) : una(c.length, 'apuesta', 'apuestas')}</b>`; }
}
async function resolverPendientes() {
  if (!e.cupones.some(c => c.estado === 'pendiente' && c.patas.some(empezo))) return;
  let r;
  try { r = await h.traer('resultados.json'); } catch { return; }
  let ganado = 0, cerrados = 0;
  e.cupones = e.cupones.map(c => {
    const d = A.resolver(c, r);
    if (c.estado === 'pendiente' && d.estado !== 'pendiente') { cerrados++; e.saldo += d.pago; if (d.estado === 'ganado') ganado += d.pago; }
    return d;
  });
  guardar();
  if (cerrados) { refrescarSaldo(); setTimeout(() => decir(`${una(cerrados, 'cupón resuelto', 'cupones resueltos')}. ${ganado ? 'Cobraste ' + S(ganado) + '.' : 'Esta vez no salió.'}`), 2600); }
}

function alTocar(ev) {
  const b = ev.target.closest('button');
  if (!b) { if (ev.target === $('hoja')) cerrar(); return; }
  const d = b.dataset, si = k => k in d;
  if (si('pata')) alternar(JSON.parse(d.pata));
  else if (b.id === 'dinero') abrir('saldo', verSaldo);
  else if (b.id === 'barra-cupon') abrir('cupon', verCupon);
  else if (si('cerrar')) cerrar();
  else if (d.ver === 'saldo') abrir('saldo', verSaldo);
  else if (d.ver === 'cupones') { cerrar(); location.hash = '#cupones'; }
  else if (si('quitar')) quitar(d.quitar);
  else if (si('vaciar')) { e.patas = []; tras(); cerrar(); }
  else if (si('modo')) { e.modo = d.modo; tras(); }
  else if (si('sumar')) {
    const otros = cuentas().total - leerMonto(e.montos[d.a]);
    const v = d.sumar === 'max' ? Math.max(0, e.saldo - otros) : leerMonto(e.montos[d.a]) + d.sumar * 100;
    e.montos[d.a] = String(v / 100); tras();
  } else if (si('apostar')) apostar();
  else if (si('guardar')) {
    e.guardados = [{ id: String(Date.now()), patas: e.patas, modo: e.modo }, ...e.guardados].slice(0, 50); guardar(); decir('Cupón guardado en Mis cupones.');
  } else if (si('usar')) {
    const g = e.guardados.find(c => c.id === d.usar), vivas = g.patas.filter(p => !empezo(p));
    if (!vivas.length) { decir('Esos partidos ya empezaron.'); return; }
    e.patas = vivas; e.modo = vivas.length > 1 ? g.modo : 'simples'; e.montos = {}; e.separar = {}; tras(); abrir('cupon', verCupon);
    if (vivas.length < g.patas.length) decir('Quité los partidos que ya empezaron.');
  } else if (si('olvidar')) { e.guardados = e.guardados.filter(c => c.id !== d.olvidar); guardar(); h.repintar(); }
  else if (si('cancelar')) {
    const c = e.cupones.find(y => y.id === d.cancelar);
    if (!c || c.estado !== 'pendiente' || c.patas.some(empezo)) { decir('Ya no se puede cancelar.'); return; }
    e.cupones = e.cupones.filter(y => y !== c); e.saldo += c.monto; guardar(); refrescarSaldo();
  } else if (si('filtro')) { filtro = d.filtro; h.repintar(); }
  else if (si('rapido')) { $('nuevo-saldo').value = d.rapido; }
  else if (si('borrar')) {
    if (b.dataset.seguro) { e = inicio(); tras(); refrescarSaldo(); decir('Empezaste de cero.'); } else { b.dataset.seguro = 1; b.textContent = 'Toca otra vez para borrar todo'; }
  }
}
function alEscribir(ev) {
  const t = ev.target;
  if (t.dataset?.monto !== undefined) {
    if (ev.type === 'change') return;  // al salir del campo: redibujar aquí se comería el toque en «Apostar»
    t.value = t.value.replace(',', '.').replace(/[^\d.]/g, '').replace(/^(\d*\.\d{0,2}).*$/, '$1').slice(0, 8);
    e.montos[t.dataset.monto] = t.value; guardar(); $('cuentas').innerHTML = pieCuentas(cuentas());
  } else if (t.id === 'nuevo-saldo') { t.value = t.value.replace(/\D/g, ''); $('limite').textContent = LIMITE; $('limite').classList.remove('falta'); }
  else if (t.dataset?.separar !== undefined && ev.type === 'change') {
    const m = t.dataset.separar, ps = e.patas.filter(p => p.m === m);
    if (t.checked && !A.cuotaPartido(ps)) { t.checked = false; decir('No pueden cumplirse juntas.'); return; }
    if (t.checked) delete e.separar[m]; else e.separar[m] = true;
    tras();
  }
}

export function iniciar(ayudas) {
  h = ayudas; leer();
  document.addEventListener('click', alTocar);
  document.addEventListener('input', alEscribir);
  document.addEventListener('change', alEscribir);
  document.addEventListener('submit', ev => { if (ev.target.id === 'poner') { ev.preventDefault(); ponerSaldo($('nuevo-saldo').value); } });
  addEventListener('storage', ev => { if (ev.key === LLAVE) { leer(); refrescarSaldo(); pintarBarra(); } });
  refrescarSaldo(); pintarBarra(); $('dinero').hidden = false;
  resolverPendientes();
}

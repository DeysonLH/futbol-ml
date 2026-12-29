import * as C from './cupon.js';
import { abrirOjo } from './ojo.js';

// Python publica los datos cada día en la rama «datos». Si no se llega a ella, se usa la copia incluida en el sitio.
const FUENTES = ['https://raw.githubusercontent.com/DeysonLH/futbol-ml/datos/', 'datos/'];
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const pc = x => (x >= .995 ? '99' : x < .01 ? '<1' : Math.round(x * 100)) + ' %';
const fijo = (x, n = 1) => (x == null ? '–' : x.toFixed(n));
const fecha = (iso, o) => new Intl.DateTimeFormat('es-PE', o).format(new Date(iso));
const hora = iso => fecha(iso, { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
const dia = iso => fecha(iso, { year: 'numeric', month: '2-digit', day: '2-digit' });
const largo = iso => fecha(iso, { weekday: 'long', day: 'numeric', month: 'long' });
const cuando = iso => fecha(iso, { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
const corta = f => fecha(f + 'T12:00:00Z', { day: 'numeric', month: 'short', year: '2-digit' });
const mayus = s => s[0].toUpperCase() + s.slice(1);

let base = FUENTES[1], app, instalar;
const guardado = {}, vista = { liga: '', dia: '', tabla: 'E0', jl: 'E0', jm: 'goles', j90: false, pestana: 'resumen', seccion: 'Populares', cancha: 'todo', mercado: 'gol' };

// ---------- datos ----------
const pedir = async (raiz, ruta) => {
  const r = await fetch(raiz + ruta, { cache: 'no-cache' });
  if (!r.ok) throw new Error(ruta + ' ' + r.status);
  return r.json();
};
async function traer(ruta) {
  return guardado[ruta] ??= await pedir(base, ruta);
}
async function cargar() {
  const copias = await Promise.allSettled(FUENTES.map(f => pedir(f, 'app.json')));
  const validas = copias.map((c, i) => ({ d: c.value, f: FUENTES[i] })).filter(x => x.d?.partidos);
  if (!validas.length) throw new Error('sin datos');
  validas.sort((a, b) => b.d.generado.localeCompare(a.d.generado));
  app = validas[0].d; base = validas[0].f;
  app.partidos = app.partidos.filter(p => new Date(p.inicio) > Date.now() - 2.2 * 36e5);
}

// ---------- piezas ----------
const club = id => app.equipos[id] || { nombre: app.otros[id] || id, sigla: id.slice(0, 3).toUpperCase(), colores: ['#4b456b', '#8d86ad'] };
const claro = c => { const [r, g, b] = [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16)); return r * .299 + g * .587 + b * .114 > 150; };
// Escudos propios, dibujados con los colores del club: los oficiales son marcas registradas.
function escudo(id, t = 24) {
  const { colores: [a, b], sigla } = club(id), k = 'c' + id + t;
  const letra = t > 30 ? `<text x="20" y="26" text-anchor="middle" font-size="12.5" font-weight="800" letter-spacing="-.3" fill="${claro(a) ? '#14101f' : '#fff'}">${esc(sigla)}</text>` : '';
  return `<svg class="escudo" width="${t}" height="${t * 1.1}" viewBox="0 0 40 44" aria-hidden="true"><clipPath id="${k}"><path d="M20 1.500c5 3 11 4 17 4V22c0 10-7 16.500-17 20.500C10 38.500 3 32 3 22V5.500c6 0 12-1 17-4Z"/></clipPath><g clip-path="url(#${k})"><path fill="${a}" d="M0 0h40v44H0z"/><path fill="${b}" d="${t > 30 ? 'M0 31h40v4H0z' : 'M20 0h20v44H20z'}"/></g><path d="M20 1.500c5 3 11 4 17 4V22c0 10-7 16.500-17 20.500C10 38.500 3 32 3 22V5.500c6 0 12-1 17-4Z" fill="none" stroke="#ffffff55" stroke-width="1.500"/>${letra}</svg>`;
}
const barra3 = p => `<div class="barra3" aria-hidden="true">${['local', 'empate', 'visita'].map((k, i) => `<i style="width:${p[i] * 100}%;background:var(--${k})"></i>`).join('')}</div>`;
const chips = (grupo, ops, activo) => ops.map(([v, t]) => `<button class="chip" data-${grupo}="${esc(v)}" aria-pressed="${v === activo}">${esc(t)}</button>`).join('');
const ligas = () => Object.entries(app.ligas).map(([k, l]) => [k, l.nombre]);
const vacio = t => `<div class="vacio"><p>${t}</p></div>`;
const pie = () => `<p class="pie">Actualizado el ${fecha(app.generado, { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })}. Son estimaciones estadísticas, no certezas. Solo para mayores de 18: si apostar deja de ser un juego, busca ayuda.</p>`;

// ---------- partidos ----------
function filaPartido(p) {
  const f = p.p.indexOf(Math.max(...p.p));
  return `<a class="partido" href="#partido-${p.id}" ${location.hash === '#partido-' + p.id ? 'aria-current="true"' : ''}><span class="hora n">${hora(p.inicio)}</span><div>
    <div class="eq">${escudo(p.l)}<span>${esc(club(p.l).nombre)}</span></div><div class="eq">${escudo(p.v)}<span>${esc(club(p.v).nombre)}</span></div></div>
    <div class="prob n"><span class="${f === 0 ? 'fav' : ''}">${pc(p.p[0])}</span><span class="${f === 2 ? 'fav' : ''}">${pc(p.p[2])}</span></div>${barra3(p.p)}</a>`;
}
// El destacado: de los próximos tres días, el que junta a los equipos mejor ubicados en su tabla
function destacado(lista) {
  const puesto = id => app.ligas[club(id).liga].tabla.findIndex(f => f.id === id);
  const pronto = lista.filter(p => new Date(p.inicio) - new Date(lista[0].inicio) < 3 * 864e5);
  return pronto.sort((a, b) => puesto(a.l) + puesto(a.v) - puesto(b.l) - puesto(b.v))[0];
}
function verPartidos() {
  const dias = [...new Set(app.partidos.map(p => dia(p.inicio)))];
  if (vista.dia && !dias.includes(vista.dia)) vista.dia = '';
  const lista = app.partidos.filter(p => (!vista.dia || dia(p.inicio) === vista.dia) && (!vista.liga || p.liga === vista.liga));
  const d = destacado(lista), porDia = {};
  for (const p of lista) ((porDia[dia(p.inicio)] ??= {})[p.liga] ??= []).push(p);
  return `<header class="titulo"><h1>Partidos</h1></header>
  <div class="fila-desliza"><button class="dia" data-dia="" aria-pressed="${!vista.dia}"><b>${app.partidos.length}</b>Todos</button>${dias.map(x => {
    const i = app.partidos.find(p => dia(p.inicio) === x).inicio;
    return `<button class="dia" data-dia="${x}" aria-pressed="${vista.dia === x}">${mayus(fecha(i, { weekday: 'short' }).replace('.', ''))}<b>${fecha(i, { day: 'numeric' })}</b></button>`;
  }).join('')}</div>
  <div class="fila-desliza">${chips('liga', [['', 'Todas'], ...ligas()], vista.liga)}</div>
  ${d ? `<a class="destaca" href="#partido-${d.id}"><div class="arriba"><span>${esc(app.ligas[d.liga].nombre)}</span><span>${mayus(fecha(d.inicio, { weekday: 'short', day: 'numeric', month: 'short' }))}</span></div>${duelo(d, `<b class="n">${hora(d.inicio)}</b>Partido destacado`)}${barra3(d.p)}${tres(d.p)}</a>` : vacio('No hay partidos con ese filtro.')}
  ${Object.values(porDia).map(g => `<div class="liga"><h2>${mayus(largo(Object.values(g)[0][0].inicio))}</h2></div>${Object.entries(g).map(([l, ps]) => `<div class="liga" style="margin-top:8px"><h3>${esc(app.ligas[l].nombre)}</h3><span>${esc(app.ligas[l].pais)}</span></div><div class="carta partidos">${ps.map(filaPartido).join('')}</div>`).join('')}`).join('')}${pie()}`;
}
const duelo = (p, medio, enlace) => `<div class="duelo">${[p.l, p.v].map(id => { const t = `${escudo(id, 62)}<span>${esc(club(id).nombre)}</span>`; return enlace ? `<div><a href="#equipo-${id}" style="display:grid;justify-items:center;gap:9px">${t}</a></div>` : `<div>${t}</div>`; }).join(`<div class="medio">${medio}</div>`)}</div>`;
const tres = p => `<div class="tres n"><span><b>${pc(p[0])}</b>Local</span><span><b>${pc(p[1])}</b>Empate</span><span><b>${pc(p[2])}</b>Visita</span></div>`;

// ---------- ficha del partido ----------
async function verPartido(id) {
  const cab = app.partidos.find(p => p.id === id);
  if (!cab) return volver() + vacio('Ese partido ya se jugó o no está en la lista.');
  const f = await traer(`partidos/${id}.json`);
  const cuerpo = { resumen: verResumen, mercados: verMercados, promedios: verPromedios, jugadores: verPlantel }[vista.pestana](f);
  return `${volver()}<div class="destaca"><div class="arriba"><span>${esc(app.ligas[f.liga].nombre)}, fecha ${f.jornada}</span><span>${mayus(fecha(f.inicio, { weekday: 'short', day: 'numeric', month: 'short' }))}</span></div>
    ${duelo(f, `<b class="n">${hora(f.inicio)}</b>`, true)}${barra3(f.p)}${tres(f.p)}</div>
  <div class="pegado"><div class="segmento">${[['resumen', 'Resumen'], ['mercados', 'Mercados'], ['promedios', 'Promedios'], ['jugadores', 'Jugadores']].map(([k, t]) => `<button data-pestana="${k}" aria-pressed="${vista.pestana === k}">${t}</button>`).join('')}</div></div>${cuerpo}${pie()}`;
}
const volver = () => '<button class="volver" data-volver>‹ Volver</button>';
const buscaGrupo = (f, id) => f.grupos.find(g => g.id === id);

function verResumen(f) {
  const m = buscaGrupo(f, 'marcador').filas[0], a = buscaGrupo(f, 'ambos').filas[0], g = buscaGrupo(f, 'goles').filas[4], e = f.esperado;
  const top = goleadores(f, 'gol').slice(0, 3);
  return `<div class="carta resumen"><p>${esc(f.resumen.texto)}</p><p class="autor">${f.resumen.autor === 'gemini' ? 'Redactado por Gemini con los números del modelo.' : 'Resumen automático con los números del modelo.'}</p></div>
  <div class="cifras">
    <div class="carta"><b class="n">${fijo(e.goles[0])} – ${fijo(e.goles[1])}</b><span class="suave chico">Goles esperados</span></div>
    <div class="carta"><b class="n">${m.n}</b><span class="suave chico">Marcador más probable, ${pc(m.p)}</span></div>
    <div class="carta"><b class="n">${pc(g.p)}</b><span class="suave chico">Más de 2.5 goles</span></div>
    <div class="carta"><b class="n">${pc(a.p)}</b><span class="suave chico">Ambos anotan</span></div></div>
  <div class="carta">${encabezado(f)}${[['tiros', 'Tiros'], ['arco', 'Tiros al arco'], ['corners', 'Córners'], ['tarjetas', 'Tarjetas'], ['faltas', 'Faltas']].map(([k, t]) => comparar(t, e[k][0], e[k][1])).join('')}<p class="nota">Lo que el modelo espera para este partido.</p></div>
  ${top.length ? `<div class="carta"><h2>Quién puede anotar</h2>${top.map(j => filaJugador(f, j, 'gol')).join('')}<p class="nota">Si salen de titulares.</p></div>` : ''}
  ${f.directo.length ? `<div class="carta"><h2>Últimos enfrentamientos</h2>${f.directo.map(filaJuego).join('')}</div>` : ''}`;
}
const encabezado = f => `<div class="cabeza2"><span>${escudo(f.l, 22)}${esc(club(f.l).nombre)}</span><span>${esc(club(f.v).nombre)}${escudo(f.v, 22)}</span></div>`;
function comparar(t, a, b, n = 1) {
  if (a == null || b == null) return '';
  const max = Math.max(a, b, .01);
  return `<div class="par"><div class="t n"><b>${fijo(a, n)}</b><span>${t}</span><b>${fijo(b, n)}</b></div><div class="dos" aria-hidden="true"><i style="--c:var(--local);--p:${a / max}"></i><i style="--c:var(--visita);--p:${b / max}"></i></div></div>`;
}
const filaJuego = m => `<div class="juego"><span class="suave chico n">${corta(m.f)}</span><span>${esc(club(m.l).nombre)} – ${esc(club(m.v).nombre)}</span><b class="n">${m.g.join(' - ')}</b></div>`;

function verMercados(f) {
  const secciones = [...new Set(f.grupos.map(g => g.seccion))];
  if (!secciones.includes(vista.seccion)) vista.seccion = secciones[0];
  const casas = f.casas ? `La cifra grande es la probabilidad del modelo. Debajo, la cuota promedio de hasta ${f.casas} casas; «est.» es una estimada. Toca una para agregarla a tu cupón de prueba.` : 'Aún no hay cuotas publicadas para este partido, así que todas son estimadas (est.). Toca una para agregarla a tu cupón de prueba.';
  return `<div class="fila-desliza">${chips('seccion', secciones.map(s => [s, s]), vista.seccion)}</div>
  ${f.grupos.filter(g => g.seccion === vista.seccion).map((g, i) => `<details class="carta" ${i < 3 ? 'open' : ''}><summary>${esc(g.nombre)}</summary><div class="dentro">${pintarGrupo(f, g)}${g.nota ? `<p class="nota">${esc(g.nota)}</p>` : ''}</div></details>`).join('')}
  ${compara(f)}<p class="nota">${casas}</p>`;
}
// La comparación con las casas va aparte, para no repetirla en cada botón
function compara(f) {
  const l = f.grupos.filter(g => g.seccion === vista.seccion).flatMap(g => g.filas.filter(x => x.m != null).map(x => ({ g, x, d: x.p - x.m }))).sort((a, b) => Math.abs(b.d) - Math.abs(a.d)).slice(0, 3);
  return l.length ? `<div class="carta"><h2>Dónde difiere de las casas</h2>${l.map(({ g, x }) => `<div class="juego" style="grid-template-columns:minmax(0,1fr) auto"><span>${esc(x.n)} <span class="suave chico">${esc(g.nombre)}</span></span><span class="n"><b>${pc(x.p)}</b> <span class="suave chico">casas ${pc(x.m)}</span></span></div>`).join('')}<p class="nota">Cuando difieren mucho, lo normal es que se equivoque el modelo: las casas conocen lesiones y alineaciones.</p></div>` : '';
}
const opcion = (f, g, i, corto) => { const x = g.filas[i]; return C.boton(f, g, i, x, 'op', `${corto ? '' : `<span>${esc(x.n)}</span>`}<span class="v n"><b>${pc(x.p)}</b><small>${C.cuota(x).toFixed(2)}${x.c ? '' : ' est.'}</small></span><i style="width:${x.p * 100}%"></i>`); };
function pintarGrupo(f, g) {
  if (g.filas[0].n.startsWith('Más de ')) {
    let h = '<div class="lineas"><span></span><span class="cab">Más de</span><span class="cab">Menos de</span>';
    for (let i = 0; i < g.filas.length; i += 2) h += `<span class="x n">${esc(g.filas[i].n.slice(7))}</span>${opcion(f, g, i, 1)}${opcion(f, g, i + 1, 1)}`;
    return h + '</div>';
  }
  if (g.id.startsWith('resultado')) return `<div class="rejilla">${g.filas.map((x, i) => opcion(f, g, i)).join('')}</div>`;
  return g.filas.map((x, i) => opcion(f, g, i)).join('');
}

const METRICAS = [['goles', 'Goles'], ['tiros', 'Tiros'], ['arco', 'Tiros al arco'], ['corners', 'Córners'], ['tarjetas', 'Tarjetas'], ['faltas', 'Faltas'], ['fueras', 'Fueras de juego'], ['atajadas', 'Atajadas'], ['posesion', 'Posesión (%)']];
function verPromedios(f) {
  const a = club(f.l).prom, b = club(f.v).prom, sitio = vista.cancha === 'sitio';
  const x = sitio ? a.casa : a.todo, y = sitio ? b.fuera : b.todo;
  if (!x.pj || !y.pj) return vacio('Todavía no hay partidos suficientes.');
  const de = (t, k) => `<div class="par"><div class="t n"><b>${x[k]}/${x.pj}</b><span>${t}</span><b>${y[k]}/${y.pj}</b></div><div class="dos" aria-hidden="true"><i style="--c:var(--local);--p:${x[k] / x.pj}"></i><i style="--c:var(--visita);--p:${y[k] / y.pj}"></i></div></div>`;
  return `<div class="segmento"><button data-cancha="todo" aria-pressed="${!sitio}">Toda la temporada</button><button data-cancha="sitio" aria-pressed="${sitio}">En casa / de visita</button></div>
  <div class="carta">${encabezado(f)}${METRICAS.map(([k, t]) => comparar(t, x[k + '_favor'], y[k + '_favor'], k === 'goles' ? 2 : 1)).join('')}<p class="nota">Promedio por partido.</p></div>
  <div class="carta"><h2>Lo que reciben</h2>${METRICAS.slice(0, 5).map(([k, t]) => comparar(t, x[k + '_contra'], y[k + '_contra'], k === 'goles' ? 2 : 1)).join('')}<p class="nota">Lo que les hacen sus rivales. Menos es mejor en goles, tiros y córners.</p></div>
  <div class="carta"><h2>Tendencias</h2>${de('Más de 2.5 goles', 'mas25')}${de('Ambos anotan', 'ambos')}${de('Más de 9.5 córners', 'corners95')}${de('Más de 4.5 tarjetas', 'tarjetas45')}${de('Arco en cero', 'cero')}</div>
  ${[f.l, f.v].map(id => `<div class="carta"><h2>Últimos 10 de ${esc(club(id).nombre)}</h2>${rachaDe(id)}</div>`).join('')}`;
}
const letra = (m, id) => { const [a, b] = m.l === id ? m.g : [m.g[1], m.g[0]]; return a > b ? 'G' : a === b ? 'E' : 'P'; };
const punto = l => `<span class="punto ${l}" title="${{ G: 'Ganó', E: 'Empató', P: 'Perdió' }[l]}">${l}</span>`;
const rachaDe = id => club(id).racha.map(m => `<div class="juego" style="grid-template-columns:24px minmax(0,1fr) auto">${punto(letra(m, id))}<span>${esc(club(m.l === id ? m.v : m.l).nombre)} <span class="suave chico">${m.l === id ? 'en casa' : 'de visita'}</span></span><b class="n">${m.g.join(' - ')}</b></div>`).join('');

const MERCADOS_J = [['gol', 'Anota'], ['gol2', 'Anota 2 o más'], ['tiros1', '1+ tiro'], ['tiros2', '2+ tiros'], ['tiros3', '3+ tiros'], ['arco1', '1+ al arco'], ['arco2', '2+ al arco'], ['asis', 'Asiste'], ['tarjeta', 'Recibe tarjeta'], ['atajadas', 'Atajadas']];
const goleadores = (f, k) => ['local', 'visita'].flatMap(l => f.jugadores[l].map(j => ({ ...j, lado: l, club: l === 'local' ? f.l : f.v }))).filter(j => j.p).sort((a, b) => b.p[k] - a.p[k]);
const DATO = { gol: ['goles', 'goles'], gol2: ['goles', 'goles'], tiros1: ['tiros', 'tiros'], tiros2: ['tiros', 'tiros'], tiros3: ['tiros', 'tiros'], arco1: ['arco', 'al arco'], arco2: ['arco', 'al arco'], asis: ['asistencias', 'asistencias'], tarjeta: ['tarjetas', 'tarjetas'] };
const ETIQUETA = Object.fromEntries([['gol', 'Anota'], ['gol2', 'Anota 2 o más'], ['tiros1', '1 tiro o más'], ['tiros2', '2 tiros o más'], ['tiros3', '3 tiros o más'], ['arco1', '1 tiro al arco o más'], ['arco2', '2 tiros al arco o más'], ['asis', 'Asiste'], ['tarjeta', 'Recibe tarjeta']]);
const filaJugador = (f, j, k) => C.botonJugador(f, j, k, ETIQUETA[k], 'jug', `${escudo(j.club, 26)}<div><div class="nom">${esc(j.n)}</div><div class="suave chico n">${fijo(j.p90[DATO[k][0]], 2)} ${DATO[k][1]} /90 min, titular ${j.tit} de ${j.de}</div><div class="riel" aria-hidden="true"><i style="width:${j.p[k] * 100}%;--c:var(--${j.lado})"></i></div></div><span class="val n">${pc(j.p[k])}<small>${C.cuota({ p: j.p[k] }).toFixed(2)} est.</small></span>`);
function verPlantel(f) {
  const k = vista.mercado, menu = `<div class="fila-desliza">${chips('mercado', MERCADOS_J, k)}</div>`;
  if (k === 'atajadas') return menu + f.grupos.filter(g => g.id.startsWith('atajadas')).map(g => `<div class="carta"><h2>${esc(g.nombre)}</h2><div style="margin-top:12px">${pintarGrupo(f, g)}</div></div>`).join('');
  const l = goleadores(f, k);
  return `${menu}<div class="carta">${l.map(j => filaJugador(f, j, k)).join('') || vacio('Aún no hay datos de jugadores.')}</div><p class="nota">Probabilidad si el jugador sale de titular. Las alineaciones se confirman una hora antes; «titular 4 de 5» cuenta los últimos partidos de su equipo.</p>`;
}

// ---------- tablas y equipos ----------
function verTablas() {
  const l = app.ligas[vista.tabla];
  return `<header class="titulo"><h1>Tablas</h1></header><div class="fila-desliza">${chips('tabla', ligas(), vista.tabla)}</div>
  <div class="carta" style="padding:10px 12px"><table class="tabla n"><thead><tr><th>#</th><th class="nombre">Equipo</th><th>PJ</th><th class="ocultable">G</th><th class="ocultable">E</th><th class="ocultable">P</th><th>DG</th><th>Pts</th><th class="ocultable">Últimos 5</th></tr></thead><tbody>
  ${l.tabla.map((f, i) => `<tr><td class="suave">${i + 1}</td><td class="nombre"><a href="#equipo-${f.id}">${escudo(f.id, 22)}<span>${esc(club(f.id).nombre)}</span></a></td><td>${f.pj}</td><td class="ocultable">${f.g}</td><td class="ocultable">${f.e}</td><td class="ocultable">${f.p}</td><td>${f.gf - f.gc > 0 ? '+' : ''}${f.gf - f.gc}</td><td class="pts">${f.pts}</td><td class="ocultable" style="white-space:nowrap">${[...f.ult].map(punto).join('')}</td></tr>`).join('')}</tbody></table></div>
  <p class="nota">Calculada con los resultados hasta el ${corta(l.hasta)}. No incluye sanciones de puntos y desempata por diferencia de goles. Toca un equipo para ver sus promedios.</p>`;
}
async function verEquipo(id) {
  const e = app.equipos[id];
  if (!e) return volver() + vacio('No tengo datos de ese equipo.');
  const js = (await traer(`jugadores/${e.liga}.json`)).filter(j => j.e === id).sort((a, b) => b.goles - a.goles || b.tiros - a.tiros).slice(0, 8);
  const s = app.partidos.filter(p => p.l === id || p.v === id), t = app.ligas[e.liga].tabla, i = t.findIndex(f => f.id === id), c = e.prom;
  return `${volver()}<div class="destaca"><div class="duelo" style="grid-template-columns:auto 1fr;margin:4px 0;justify-items:start">${escudo(id, 74)}<div style="justify-items:start;text-align:left;gap:4px"><h1>${esc(e.nombre)}</h1><span>${i + 1}.º de ${esc(app.ligas[e.liga].nombre)}, ${t[i].pts} puntos</span></div></div></div>
  ${s.length ? `<div class="carta partidos">${s.slice(0, 3).map(filaPartido).join('')}</div>` : ''}
  <div class="carta"><h2>Promedios por partido</h2><table class="tabla n" style="margin-top:8px"><thead><tr><th class="nombre"></th><th>Todo</th><th>En casa</th><th>Visita</th><th>Recibe</th></tr></thead><tbody>${METRICAS.map(([k, n]) => `<tr><td class="nombre">${n}</td>${[c.todo, c.casa, c.fuera].map(x => `<td>${fijo(x[k + '_favor'], k === 'goles' ? 2 : 1)}</td>`).join('')}<td class="suave">${fijo(c.todo[k + '_contra'], k === 'goles' ? 2 : 1)}</td></tr>`).join('')}</tbody></table></div>
  <div class="carta"><h2>Goleadores</h2>${js.map(j => `<div class="juego" style="grid-template-columns:minmax(0,1fr) auto"><span>${esc(j.n)} <span class="suave chico">${j.pj} partidos, ${j.tiros} tiros</span></span><b class="n">${j.goles}</b></div>`).join('')}</div>
  <div class="carta"><h2>Últimos 10</h2>${rachaDe(id)}</div>`;
}

// ---------- jugadores ----------
const RANKING = [['goles', 'Goles'], ['asistencias', 'Asistencias'], ['tiros', 'Tiros'], ['arco', 'Tiros al arco'], ['tarjetas', 'Tarjetas'], ['faltas', 'Faltas'], ['atajadas', 'Atajadas']];
async function verJugadores() {
  await traer(`jugadores/${vista.jl}.json`);
  return `<header class="titulo"><h1>Jugadores</h1></header><div class="fila-desliza">${chips('jl', ligas(), vista.jl)}</div><div class="fila-desliza">${chips('jm', RANKING, vista.jm)}</div>
  <div class="segmento"><button data-j90="" aria-pressed="${!vista.j90}">Total</button><button data-j90="1" aria-pressed="${vista.j90}">Cada 90 minutos</button></div>
  <input class="buscar" id="busca" type="search" placeholder="Buscar jugador o equipo" aria-label="Buscar jugador o equipo" autocomplete="off"><div id="ranking">${ranking('')}</div>`;
}
function ranking(q) {
  const m = vista.jm, llano = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase(), b = llano(q);
  const l = guardado[`jugadores/${vista.jl}.json`].map(j => ({ ...j, v: vista.j90 ? j[m] / j.min * 90 : j[m] })).filter(j => j.v > 0 && (!vista.j90 || j.min >= 450)).sort((x, y) => y.v - x.v || x.min - y.min);
  const max = l[0]?.v || 1, r = l.map((j, i) => ({ ...j, i })).filter(j => !b || llano(j.n + ' ' + club(j.e).nombre).includes(b)).slice(0, 60);
  return r.length ? `<div class="carta">${r.map(j => `<div class="jug"><span class="suave n" style="width:22px">${j.i + 1}</span><div><div class="nom">${esc(j.n)}</div><a class="suave chico" href="#equipo-${j.e}">${esc(club(j.e).nombre)}, ${j.min} min</a><div class="riel" aria-hidden="true"><i style="width:${j.v / max * 100}%"></i></div></div><span class="val n">${vista.j90 ? j.v.toFixed(2) : j.v}</span></div>`).join('')}</div><p class="nota">Temporada en curso, desde 270 minutos jugados${vista.j90 ? ' (450 en esta vista)' : ''}.</p>` : vacio('Nadie coincide con esa búsqueda.');
}

// ---------- precisión ----------
async function verPrecision() {
  const d = await traer('precision.json'), n = d.partidos.toLocaleString('es-PE'), c = d.calibracion;
  const X = v => 40 + v * 260, Y = v => 270 - v * 250, r = d.mercados[0], bien = d.ultimos.filter(u => letraDe(u) === u.p.indexOf(Math.max(...u.p))).length;
  return `<header class="titulo"><h1>Precisión</h1></header><p class="suave" style="margin-bottom:18px;max-width:62ch">El modelo se probó en ${n} partidos que no vio al entrenar, de ${corta(d.desde)} a ${corta(d.hasta)}. Esto es lo que de verdad acierta.</p>
  <div class="cifras"><div class="carta"><b class="n">${pc(r.acierto)}</b><span class="suave chico">de resultados acertados entre tres opciones</span></div><div class="carta"><b class="n">${bien} de ${d.ultimos.length}</b><span class="suave chico">en los últimos partidos</span></div></div>
  <div class="dos-col"><div class="carta"><h2>Cuando dice 70 %, ¿pasa el 70 %?</h2><svg viewBox="0 0 320 306" width="100%" role="img" aria-label="Probabilidad que dio el modelo frente a lo que ocurrió" style="margin-top:8px;max-width:420px">
    ${[0, .25, .5, .75, 1].map(v => `<path d="M${X(0)} ${Y(v)}H${X(1)}" stroke="#ffffff14"/><text x="34" y="${Y(v) + 4}" text-anchor="end" font-size="11" fill="#aaa4c6">${v * 100}</text><text x="${X(v)}" y="288" text-anchor="middle" font-size="11" fill="#aaa4c6">${v * 100}</text>`).join('')}
    <path d="M${X(0)} ${Y(0)}L${X(1)} ${Y(1)}" stroke="#7d7799" stroke-dasharray="4 5"/><path d="M${c.map(p => X(p.dijo) + ' ' + Y(p.paso)).join('L')}" fill="none" stroke="#9d86ff" stroke-width="2.500"/>${c.map(p => `<circle cx="${X(p.dijo)}" cy="${Y(p.paso)}" r="4.500" fill="#9d86ff"><title>Dijo ${pc(p.dijo)}, ocurrió ${pc(p.paso)}</title></circle>`).join('')}<text x="170" y="303" text-anchor="middle" font-size="11" fill="#aaa4c6">Probabilidad que dio (%)</text></svg><p class="nota">En vertical, las veces que ocurrió (%). La línea punteada es lo perfecto.</p></div>
  <div class="carta"><h2>Acierto por mercado</h2>${d.mercados.map(m => `<div class="medida"><div class="t"><span>${esc(m.mercado)}</span><span class="n"><b>${pc(m.acierto)}</b> <span class="suave chico">/ ${pc(m.acierto_base)}</span></span></div><div class="jug" style="display:block;padding:0;border:0"><div class="riel"><i style="width:${m.acierto * 100}%"></i></div></div></div>`).join('')}<p class="nota">El segundo número es lo que se acierta diciendo siempre lo más común en cada liga. Cuando ambos se parecen, ese mercado es difícil de predecir.</p></div></div>
  <div class="carta" style="margin-top:14px"><h2>Frente a las casas de apuestas</h2><p style="margin-top:8px">Las casas predicen mejor. En el resultado, su error es ${r.casas.toFixed(3)} y el del modelo ${r.modelo_mismos.toFixed(3)}, sobre ${r.n_casas.toLocaleString('es-PE')} partidos (menos es mejor). Decir siempre lo típico de cada liga da ${r.base.toFixed(3)}. Por eso esta app sirve para entender un partido, no para ganarle a la casa.</p></div>
  <div class="carta"><h2>Últimos resultados</h2>${d.ultimos.slice(0, 30).map(u => { const o = letraDe(u), ok = o === u.p.indexOf(Math.max(...u.p)); return `<div class="juego" style="grid-template-columns:minmax(0,1fr) auto auto"><span>${esc(club(u.l).nombre)} – ${esc(club(u.v).nombre)} <span class="suave chico">${corta(u.f)}</span></span><b class="n">${u.g.join(' - ')}</b><span class="punto ${ok ? 'G' : 'P'}" style="width:auto;padding:0 8px" title="${ok ? 'Acertó' : 'Falló'}">${pc(u.p[o])}</span></div>`; }).join('')}<p class="nota">El color dice si el favorito del modelo ganó. El número es la probabilidad que le daba a lo que ocurrió.</p></div>`;
}
const letraDe = u => u.g[0] > u.g[1] ? 0 : u.g[0] === u.g[1] ? 1 : 2;

// ---------- descargar ----------
function verDescargar() {
  const dentro = matchMedia('(display-mode: standalone)').matches || navigator.standalone;
  const h = app.historial;
  return `<header class="titulo"><h1>Descargar</h1></header><div class="dos-col">
  <div class="carta">${dentro ? '<h2>Ya la tienes instalada</h2><p class="suave" style="margin-top:6px">Se actualiza sola cada vez que la abres.</p>' : `<h2>Llévala en el celular</h2><p class="suave" style="margin:6px 0 16px">Se instala desde el navegador, sin tienda. Ocupa muy poco y abre a pantalla completa.</p>${instalar ? '<button class="boton" data-instalar>Instalar Fútbol ML</button>' : ''}
    <h3 style="margin-top:18px">Android</h3><ol class="pasos"><li>Abre este enlace en Chrome.</li><li>Toca los tres puntos y luego «Instalar app» o «Agregar a la pantalla principal».</li></ol>
    <h3 style="margin-top:18px">iPhone</h3><ol class="pasos"><li>Abre este enlace en Safari.</li><li>Toca Compartir y luego «Agregar a inicio».</li></ol>`}</div>
  <div class="carta qr"><h2>Ábrela en el celular</h2><img src="iconos/qr.svg" alt="Código QR para abrir la app"><p class="suave chico centro">Escanéalo con la cámara.</p></div></div>
  <div class="carta" style="margin-top:14px"><h2>Cómo funciona</h2><p style="margin-top:8px">Python aprende de ${h.partidos.toLocaleString('es-PE')} partidos desde 2006 y de ${h.jugadores.toLocaleString('es-PE')} jugadores de esta temporada. Con scikit-learn y XGBoost estima goles, tiros, córners y tarjetas, y de ahí calcula cada mercado. ${app.gemini ? 'Gemini solo redacta los resúmenes: no calcula ninguna probabilidad.' : ''}</p>
  <p class="nota">Datos: <a href="https://github.com/oladeeayo/open-matchday" style="text-decoration:underline">open-matchday</a> y <a href="https://github.com/xgabora/Club-Football-Match-Data-2000-2025" style="text-decoration:underline">Club Football Match Data</a>, con información de Football-Data.co.uk. Uso personal y no comercial. <a href="https://github.com/DeysonLH/futbol-ml" style="text-decoration:underline">Ver el código</a>.</p></div>${pie()}`;
}

// ---------- navegación ----------
const PAGINAS = { partidos: verPartidos, tablas: verTablas, jugadores: verJugadores, precision: verPrecision, descargar: verDescargar, cupones: C.verCupones };
let pagina = '', ficha = '', turno = 0;
const grande = matchMedia('(min-width:1000px)');
async function pintar(donde, crear) {
  const mio = donde.turno = ++turno;
  let h;
  try { h = await crear(); } catch { h = vacio('No pude cargar los datos. Revisa tu conexión.<br><button class="chip" data-reintentar style="margin-top:12px">Reintentar</button>'); }
  if (donde.turno === mio) donde.innerHTML = h;
}
async function ir() {
  const [, tipo, id] = location.hash.match(/^#(partido|equipo)-(.+)$/) || [];
  const nueva = tipo ? pagina || (tipo === 'equipo' ? 'tablas' : 'partidos') : PAGINAS[location.hash.slice(1)] ? location.hash.slice(1) : 'partidos';
  const cambia = nueva !== pagina;
  pagina = nueva;
  document.body.classList.toggle('ficha', !!tipo);
  document.body.classList.toggle('ancho', !tipo && ['precision', 'descargar', 'cupones'].includes(pagina));
  document.querySelectorAll('#barra [data-tab]').forEach(a => a.toggleAttribute('aria-current', a.dataset.tab === pagina));
  if (cambia || !$('lista').innerHTML) { await pintar($('lista'), PAGINAS[pagina]); $('lista').scrollTop = 0; if (!tipo) scrollTo(0, 0); }
  const objetivo = tipo ? tipo + '-' + id : grande.matches && !ficha && app.partidos.length ? 'partido-' + destacado(app.partidos).id : '';
  if (objetivo && objetivo !== ficha) {
    ficha = objetivo;
    await pintar($('detalle'), verFicha); $('detalle').scrollTop = 0;
  }
  if (tipo) scrollTo(0, 0);
  document.querySelectorAll('.partido').forEach(a => a.toggleAttribute('aria-current', a.hash === location.hash));
}
const verFicha = () => ficha.startsWith('partido-') ? verPartido(ficha.slice(8)) : verEquipo(ficha.slice(7));

document.addEventListener('click', async e => {
  const b = e.target.closest('button');
  if (!b) return;
  const d = b.dataset;
  if ('volver' in d) { history.length > 1 ? history.back() : (location.hash = '#' + pagina); return; }
  if ('reintentar' in d) { location.reload(); return; }
  if ('instalar' in d) { instalar.prompt(); const r = await instalar.userChoice; if (r.outcome === 'accepted') instalar = null; pintar($('lista'), verDescargar); return; }
  const k = ['dia', 'liga', 'tabla', 'jl', 'jm', 'j90', 'pestana', 'seccion', 'cancha', 'mercado'].find(x => x in d);
  if (!k) return;
  vista[k] = k === 'j90' ? !!d.j90 : d[k];
  const enFicha = ['pestana', 'seccion', 'cancha', 'mercado'].includes(k), caja = $(enFicha ? 'detalle' : 'lista');
  const corridas = [...caja.querySelectorAll('.fila-desliza')].map(f => f.scrollLeft);
  await pintar(caja, enFicha ? verFicha : PAGINAS[pagina]);
  caja.querySelectorAll('.fila-desliza').forEach((f, i) => { f.scrollLeft = corridas[i] || 0; });
  const nuevo = [...caja.querySelectorAll(`[data-${k}]`)].find(x => x.dataset[k] === d[k]);
  nuevo?.focus({ preventScroll: true });
  if (nuevo?.classList.contains('chip') || nuevo?.classList.contains('dia')) nuevo.scrollIntoView({ block: 'nearest', inline: 'center' });
});
document.addEventListener('input', e => { if (e.target.id === 'busca') $('ranking').innerHTML = ranking(e.target.value); });
addEventListener('hashchange', ir);
grande.addEventListener('change', ir);
addEventListener('beforeinstallprompt', e => { e.preventDefault(); instalar = e; if (pagina === 'descargar' && app) pintar($('lista'), verDescargar); });
if ('serviceWorker' in navigator && location.protocol === 'https:') navigator.serviceWorker.register('sw.js');

const listo = cargar().then(() => {
  C.iniciar({ esc, pc, escudo, club, cuando, traer, app: () => app, pagina: () => pagina, repintar: () => pintar($('lista'), PAGINAS[pagina]) });
  return ir();
}).catch(() => { $('lista').innerHTML = vacio('No pude cargar los datos. Revisa tu conexión.<br><button class="chip" data-reintentar style="margin-top:12px">Reintentar</button>'); });
await Promise.race([listo, new Promise(r => setTimeout(r, 1200))]);
abrirOjo();

/* ALG CORE · Casos de uso, scripts de prueba y plan (Tomás Hnos.)
   Datos fijos: data/*.json (exportados de las planillas con scripts/04_exportar_app.py).
   Datos compartidos (si la página corre como artefacto de Claude con base): colecciones
   val (validación de casos), ejec (ejecución de pruebas), def (defectos), est (estado de tareas/riesgos/cutover). */
{
const $ = (s, r = document) => r.querySelector(s);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const nf = new Intl.NumberFormat('es-AR');
const pf = x => new Intl.NumberFormat('es-AR', { style: 'percent', maximumFractionDigits: 0 }).format(x || 0);
const fd = iso => { if (!iso) return ''; const [y, m, d] = String(iso).slice(0, 10).split('-'); return `${d}/${m}/${y}`; };
const fdt = ms => new Date(ms).toLocaleString('es-AR', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
const dnum = iso => { const [y, m, d] = iso.split('-').map(Number); return Date.UTC(y, m - 1, d) / 864e5; };
const hoy = () => { const t = new Date(); return Date.UTC(t.getFullYear(), t.getMonth(), t.getDate()) / 864e5; };
const sid = k => String(k).replace(/[^A-Za-z0-9_-]/g, '_');
const uniq = a => [...new Set(a.filter(x => x !== '' && x != null))];
const PAG = 50;

const EST_EJEC = ['Pendiente', 'OK', 'Error', 'Bloqueado', 'N/A'];
const EST_VAL = ['Pendiente', 'Validado', 'Modificar', 'No aplica'];
const EST_DEF = ['Nuevo', 'Asignado', 'Resuelto', 'Re-test', 'Cerrado', 'Rechazado'];
const SEV = ['Crítica', 'Alta', 'Media', 'Baja'];
const CLS = { OK: 'ok', Validado: 'ok', Cerrado: 'ok', Terminada: 'ok', Cumple: 'ok', Hecho: 'ok', Conciliado: 'ok', Mitigado: 'ok', Aceptado: 'ok',
  Error: 'error', 'No cumple': 'error', Rechazado: 'neutro', Atrasada: 'error', Bloqueada: 'error', 'Con problemas': 'error', 'Con diferencias': 'error', Materializado: 'error',
  Bloqueado: 'aviso', Modificar: 'aviso', 'En curso': 'info', Asignado: 'info', Resuelto: 'info', 'Re-test': 'info', Nuevo: 'aviso',
  Crítica: 'error', Alta: 'error', Media: 'aviso', Baja: 'neutro', 'Sin evidencia ALG': 'neutro', Abierto: 'aviso' };
const st = (v) => `<span class="th-status th-status--${CLS[v] || 'neutro'}">${esc(v || 'Pendiente')}</span>`;

const S = { db: null, user: null, uid: '', names: {}, val: {}, ejec: {}, def: {}, est: {}, f: {}, pag: {}, sel: {}, nuevoDef: null, vista: '' };
const main = $('#main');

function toast(msg, err) {
  const t = document.createElement('div'); t.className = 'th-toast' + (err ? ' err' : ''); t.setAttribute('role', 'status'); t.textContent = msg;
  document.body.appendChild(t); setTimeout(() => t.remove(), err ? 6000 : 2500);
}
const objs = j => j.filas.map(r => Object.fromEntries(j.campos.map((c, i) => [c, r[i]])));

// ---------------------------------------------------------------- datos
let CU = [], PROC = [], E2E = [], UAT = [], DATOS = null, PLAN = null, IT = [], CUX = {}, E2EN = {};
async function cargar() {
  const nombres = ['cu', 'procesos', 'e2e', 'uat', 'datos', 'plan'];
  let listos = 0;
  const res = await Promise.all(nombres.map(n => fetch(`data/${n}.json`).then(r => { if (!r.ok) throw new Error(n); return r.json(); })
    .then(j => { listos++; $('#carga') && ($('#carga').textContent = `Cargando datos… ${listos} de ${nombres.length}`); return j; })));
  const [cu, pr, e2e, uat, datos, plan] = res;
  CU = objs(cu); PROC = objs(pr); UAT = objs(uat); DATOS = datos; PLAN = plan;
  E2E = e2e.filas.map(r => ({ id: r[0], ciclo: r[1], nombre: r[2], negocio: e2e.negocio_app[r[3]] || r[3], paso: r[4], idn1: r[5], n1: r[6], rol: r[7], accion: r[8], datos: r[9], resultado: r[10], control: r[11] }));
  CU.forEach(c => { CUX[c.id] = c; });
  E2E.forEach(p => { (E2EN[p.ciclo] ||= { nombre: p.nombre, negocio: p.negocio, pasos: [] }).pasos.push(p); });
  for (const c of CU) {
    if (c.ciclo) IT.push({ key: `${c.ciclo}-${c.id}`, ciclo: c.ciclo, id: c.id, negocio: c.negocio, idn1: c.idn1, texto: `${c.accion} · ${c.escenario}`, prioridad: c.prioridad, cu: c });
    if (c.regr) IT.push({ key: `IT3R-${c.id}`, ciclo: 'IT3', regr: true, id: c.id, negocio: c.negocio, idn1: c.idn1, texto: `Regresión · ${c.accion} · ${c.escenario}`, prioridad: c.prioridad, cu: c });
  }
  for (const [cid, e] of Object.entries(E2EN)) IT.push({ key: `IT2-${cid}`, ciclo: 'IT2', id: cid, negocio: e.negocio, idn1: 'E2E', texto: `Ciclo E2E: ${e.nombre} (${e.pasos.length} pasos)`, prioridad: 'Alta', e2e: cid });
}

// ---------------------------------------------------------------- base compartida
function docsOf(snap) {
  const arr = Array.isArray(snap) ? snap : (snap && (snap.docs || snap.items)) || [];
  return arr.map(d => { const data = typeof d.data === 'function' ? d.data() : (d.data ?? d); return { id: d.id ?? (d.ref && d.ref.id) ?? '', data: data || {} }; });
}
let redibujo = null;
function alCambiar() { clearTimeout(redibujo); redibujo = setTimeout(() => { refrescarVista(false); nombres(); }, 120); }
async function conectar() {
  const est = $('#db-estado');
  if (!window.claude || typeof window.claude.use !== 'function') { est.textContent = 'Solo consulta'; est.className = 'th-status th-status--neutro'; avisoSoloConsulta(); return; }
  try {
    const [db, user] = await Promise.all([window.claude.use('db'), window.claude.use('user')]);
    S.db = db; S.user = user;
    if (user) {
      try { S.uid = await user.id(); } catch (e) { S.uid = ''; }
      try { const me = await user.me(); const n = (me && me.name) || ''; if (n) { $('#u-name').textContent = n; $('#u-ini').textContent = n.trim()[0].toUpperCase(); } } catch (e) {}
    }
    if (!db) { est.textContent = 'Solo consulta'; avisoSoloConsulta(); return; }
    $('#u-role').textContent = 'Puede registrar resultados';
    est.textContent = 'Base compartida conectada'; est.className = 'th-status th-status--ok';
    const timer = setTimeout(() => { est.textContent = 'La base tarda en responder'; est.className = 'th-status th-status--aviso'; }, 10000);
    for (const col of ['val', 'ejec', 'def', 'est']) {
      try {
        db.collection(col).onSnapshot(snap => {
          clearTimeout(timer);
          const m = {}; for (const d of docsOf(snap)) m[d.data.k || d.id] = d.data;
          S[col] = m; alCambiar();
        }, err => { est.textContent = 'Error de base: ' + (err && err.message || err); est.className = 'th-status th-status--error'; });
      } catch (e) { est.textContent = 'Error de base'; est.className = 'th-status th-status--error'; }
    }
  } catch (e) { est.textContent = 'Solo consulta'; avisoSoloConsulta(); }
}
function avisoSoloConsulta() { S.soloConsulta = true; refrescarVista(true); }
async function guardar(col, key, obj) {
  if (!S.db) { toast('Esta copia es solo de consulta: los resultados se registran en la app publicada en Claude.', true); return false; }
  const data = { ...obj, k: key, por: S.uid || '', fecha: Date.now() };
  S[col] = { ...S[col], [key]: data };
  try { await S.db.collection(col).doc(sid(key)).set(data); toast('Guardado'); return true; }
  catch (e) { toast('No se pudo guardar: ' + (e && e.message || e), true); return false; }
}
async function nombres() {
  if (!S.user || !S.user.profiles) return;
  const ids = uniq(['val', 'ejec', 'def', 'est'].flatMap(c => Object.values(S[c]).map(x => x.por))).filter(id => !(id in S.names));
  if (!ids.length) return;
  try { const ps = await S.user.profiles(ids); for (const id of ids) S.names[id] = (ps && ps[id] && ps[id].name) || ''; refrescarDetalle(); } catch (e) {}
}
const quien = r => r && r.fecha ? `Último cambio: ${S.names[r.por] || 'un usuario'}, ${fdt(r.fecha)}` : 'Sin registros todavía.';
const estEjec = k => (S.ejec[k] && S.ejec[k].estado) || 'Pendiente';
const estVal = id => (S.val[id] && S.val[id].estado) || 'Pendiente';
const estGen = (k, def) => (S.est[k] && S.est[k].estado) || def;

// ---------------------------------------------------------------- listas genéricas con filtro, tabla y detalle
const sel = (id, label, opciones, valor) => `<label class="th-field"><span class="th-label">${esc(label)}</span><select class="th-select" data-f="${id}"><option value="">Todos</option>${opciones.map(o => `<option${o === valor ? ' selected' : ''}>${esc(o)}</option>`).join('')}</select></label>`;
const buscar = (valor, ph) => `<label class="th-field"><span class="th-label">Buscar</span><input class="th-input" data-f="q" value="${esc(valor || '')}" placeholder="${esc(ph)}"></label>`;

const LISTAS = {
  catalogo: {
    filtros: f => [sel('negocio', 'Negocio', uniq(CU.map(c => c.negocio)), f.negocio), sel('idn1', 'Proceso N1', uniq(CU.filter(c => !f.negocio || c.negocio === f.negocio).map(c => c.idn1 + ' ' + c.n1)), f.idn1),
      sel('prioridad', 'Prioridad', ['Alta', 'Media', 'Baja', 'Sin evidencia ALG'], f.prioridad), sel('clase', 'Clase', ['Combinatorio', 'Puntual', 'Negativo / control'], f.clase),
      sel('val', 'Validación', EST_VAL, f.val), buscar(f.q, 'ID, acción, escenario, responsable…')],
    filas: f => CU.filter(c => (!f.negocio || c.negocio === f.negocio) && (!f.idn1 || (c.idn1 + ' ' + c.n1) === f.idn1) && (!f.prioridad || c.prioridad === f.prioridad)
      && (!f.clase || c.clase === f.clase) && (!f.val || estVal(c.id) === f.val) && txt(f.q, c.id, c.accion, c.escenario, c.responsable, c.n1)),
    clave: c => c.id,
    cab: ['ID', 'N1', 'Acción / escenario', 'Prioridad', 'Validación'],
    fila: c => `<td class="id">${esc(c.id)}</td><td>${esc(c.idn1)}</td><td class="wrap">${esc(c.accion)}<div class="muted">${esc(c.escenario)}</div></td><td>${st(c.prioridad)}</td><td>${st(estVal(c.id))}</td>`,
    detalle: c => fichaCU(c) + formulario('val', c.id, EST_VAL, S.val[c.id], 'Guardar validación', false),
  },
  procesos: {
    filtros: f => [sel('negocio', 'Negocio', uniq(PROC.map(p => p.Negocio)), f.negocio), sel('prioridad', 'Prioridad', ['Alta', 'Media', 'Baja', 'Sin evidencia ALG'], f.prioridad), buscar(f.q, 'ID, proceso, líder…')],
    filas: f => PROC.filter(p => (!f.negocio || p.Negocio === f.negocio) && (!f.prioridad || p.Prioridad === f.prioridad) && txt(f.q, p['id N1'], p['Nivel 1'], p['Líder'])),
    clave: p => p['id N1'],
    cab: ['ID', 'Proceso N1', 'Negocio', 'Casos', 'Validados', 'Vol. ALG 2025', 'Prioridad'],
    fila: p => { const cs = CU.filter(c => c.idn1 === String(p['id N1'])); const v = cs.filter(c => estVal(c.id) === 'Validado').length;
      return `<td class="id">${esc(p['id N1'])}</td><td class="wrap">${esc(p['Nivel 1'])}</td><td>${esc(p.Negocio)}</td><td class="num">${nf.format(cs.length)}</td><td class="num">${nf.format(v)}</td><td class="num">${nf.format(+p['Vol. ALG 2025'] || 0)}</td><td>${st(p.Prioridad)}</td>`; },
    detalle: p => `<h2 class="th-card__title">${esc(p['id N1'])} · ${esc(p['Nivel 1'])}</h2><div class="chips">${st(p.Prioridad)}<span class="th-status th-status--info">${esc(p.Negocio)}</span></div>
      ${campo('Nivel 0', p['Nivel 0'])}${campo('Líder', p['Líder'])}${campo('Acciones / funcionalidades', p['Acciones / funcionalidades'])}${campo('Usuarios ALG reales (2024-26)', p['Usuarios ALG reales (2024-26)'])}
      ${campo('Evidencia ALG', p['Evidencia ALG'])}${campo('Tablas ALG', p['Tablas ALG'])}${campo('Observaciones', p.Observaciones)}
      <div class="acciones" style="margin-top:16px"><button class="th-btn th-btn--primario th-btn--sm" data-act="ver-cu" data-n1="${esc(p['id N1'] + ' ' + p['Nivel 1'])}" data-neg="${esc(p.Negocio)}">Ver sus casos de uso</button></div>`,
  },
  'pruebas-it': {
    filtros: f => [sel('ciclo', 'Ciclo', ['IT1', 'IT2', 'IT3'], f.ciclo), sel('negocio', 'Negocio', uniq(IT.map(r => r.negocio)), f.negocio), sel('prioridad', 'Prioridad', ['Alta', 'Media', 'Baja', 'Sin evidencia ALG'], f.prioridad),
      sel('estado', 'Estado', EST_EJEC, f.estado), buscar(f.q, 'ID, acción, escenario…')],
    filas: f => IT.filter(r => (!f.ciclo || r.ciclo === f.ciclo) && (!f.negocio || r.negocio === f.negocio) && (!f.prioridad || r.prioridad === f.prioridad)
      && (!f.estado || estEjec(r.key) === f.estado) && txt(f.q, r.id, r.texto)),
    clave: r => r.key,
    cab: ['ID', 'Ciclo', 'Negocio', 'N1', 'Prueba', 'Prioridad', 'Estado'],
    fila: r => `<td class="id">${esc(r.id)}</td><td>${esc(r.ciclo)}${r.regr ? ' <span class="muted">(regresión)</span>' : ''}</td><td>${esc(r.negocio)}</td><td>${esc(r.idn1)}</td><td class="wrap">${esc(r.texto)}</td><td>${st(r.prioridad)}</td><td>${st(estEjec(r.key))}</td>`,
    detalle: r => (r.e2e ? fichaE2E(r.e2e) : fichaCU(r.cu, true)) + formulario('ejec', r.key, EST_EJEC, S.ejec[r.key], 'Guardar resultado', true, r),
  },
  e2e: {
    filtros: f => [sel('ciclo', 'Ciclo', Object.keys(E2EN).map(k => `${k} ${E2EN[k].nombre}`), f.ciclo), sel('negocio', 'Negocio', uniq(E2E.map(p => p.negocio)), f.negocio), sel('estado', 'Estado', EST_EJEC, f.estado), buscar(f.q, 'Paso, rol, acción…')],
    filas: f => E2E.filter(p => (!f.ciclo || f.ciclo.startsWith(p.ciclo + ' ')) && (!f.negocio || p.negocio === f.negocio) && (!f.estado || estEjec('E2E-' + p.id) === f.estado) && txt(f.q, p.id, p.rol, p.accion, p.n1)),
    clave: p => p.id,
    cab: ['Paso', 'Ciclo', 'Rol', 'Acción', 'Control', 'Estado'],
    fila: p => `<td class="id">${esc(p.id)}</td><td>${esc(p.ciclo)}</td><td>${esc(p.rol)}</td><td class="wrap">${esc(p.accion)}</td><td>${esc(p.control)}</td><td>${st(estEjec('E2E-' + p.id))}</td>`,
    detalle: p => `<h2 class="th-card__title">${esc(p.id)} · paso ${esc(p.paso)}</h2><p class="muted">${esc(p.ciclo)} · ${esc(p.nombre)}</p>
      <div class="chips"><span class="th-status th-status--info">${esc(p.negocio)}</span><span class="th-status th-status--neutro">${esc(p.idn1)} ${esc(p.n1)}</span></div>
      ${campo('Rol', p.rol)}${campo('Acción a ejecutar', p.accion)}${campo('Datos de prueba', p.datos)}${campo('Resultado esperado', p.resultado)}${campo('Punto de control', p.control)}`
      + formulario('ejec', 'E2E-' + p.id, EST_EJEC, S.ejec['E2E-' + p.id], 'Guardar resultado', true, { ciclo: 'IT2', id: p.id, negocio: p.negocio, idn1: p.idn1 }),
  },
  uat: {
    filtros: f => [sel('ciclo', 'Ciclo', ['UAT1', 'UAT2'], f.ciclo), sel('negocio', 'Negocio', uniq(UAT.map(u => u.negocio)), f.negocio), sel('origen', 'Origen', uniq(UAT.map(u => u.origen)), f.origen),
      sel('estado', 'Estado', EST_EJEC, f.estado), buscar(f.q, 'ID, escenario, usuario clave…')],
    filas: f => UAT.filter(u => (!f.ciclo || u.ciclo === f.ciclo) && (!f.negocio || u.negocio === f.negocio) && (!f.origen || u.origen === f.origen)
      && (!f.estado || estEjec('UAT-' + u.id) === f.estado) && txt(f.q, u.id, u.ref, u.escenario, u.usuario)),
    clave: u => u.id,
    cab: ['ID', 'Ciclo', 'Origen', 'Negocio', 'Escenario', 'Estado'],
    fila: u => `<td class="id">${esc(u.id)}</td><td>${esc(u.ciclo)}</td><td>${esc(u.origen)}</td><td>${esc(u.negocio)}</td><td class="wrap">${esc(u.escenario)}</td><td>${st(estEjec('UAT-' + u.id))}</td>`,
    detalle: u => { const c = CUX[u.ref];
      return `<h2 class="th-card__title">${esc(u.id)}</h2><div class="chips"><span class="th-status th-status--info">${esc(u.negocio)}</span><span class="th-status th-status--neutro">${esc(u.ciclo)} · ${esc(u.origen)}</span></div>
      ${campo('Referencia', u.ref)}${campo('Proceso', u.idn1 !== '-' ? `${u.idn1} ${u.n1}` : '')}${campo('Escenario a ejecutar', u.escenario)}${c ? campo('Detalle', c.detalle) : ''}${campo('Resultado esperado', u.resultado)}${campo('Usuario clave', u.usuario)}`
      + formulario('ejec', 'UAT-' + u.id, EST_EJEC, S.ejec['UAT-' + u.id], 'Guardar resultado', true, { ciclo: u.ciclo, id: u.id, negocio: u.negocio, idn1: u.idn1 }, true); },
  },
  defectos: {
    filtros: f => [sel('ciclo', 'Ciclo', ['IT1', 'IT2', 'IT3', 'UAT1', 'UAT2', 'Hypercare'], f.ciclo), sel('negocio', 'Negocio', PLAN.negocios, f.negocio), sel('severidad', 'Severidad', SEV, f.severidad),
      sel('estado', 'Estado', EST_DEF, f.estado), buscar(f.q, 'ID, caso, descripción…')],
    filas: f => Object.values(S.def).sort((a, b) => String(b.k).localeCompare(String(a.k))).filter(d => (!f.ciclo || d.ciclo === f.ciclo) && (!f.negocio || d.negocio === f.negocio)
      && (!f.severidad || d.severidad === f.severidad) && (!f.estado || d.estado === f.estado) && txt(f.q, d.k, d.caso, d.descripcion, d.asignado)),
    clave: d => d.k,
    cab: ['ID', 'Ciclo', 'Caso', 'Negocio', 'Descripción', 'Severidad', 'Estado'],
    fila: d => `<td class="id">${esc(d.k)}</td><td>${esc(d.ciclo)}</td><td>${esc(d.caso)}</td><td>${esc(d.negocio)}</td><td class="wrap">${esc(d.descripcion)}</td><td>${st(d.severidad)}</td><td>${st(d.estado)}</td>`,
    detalle: d => formDefecto(d),
    vacio: 'Todavía no hay defectos. Registrá el primero con "Nuevo defecto" o desde una prueba con resultado Error.',
  },
  datos: {
    filtros: f => [buscar(f.q, 'ID, dato, descripción…')],
    filas: f => DATOS.filas.filter(r => txt(f.q, ...r)),
    clave: r => r[0],
    cab: ['ID', 'Dato', 'Descripción / características', 'Tablas ALG de referencia'],
    fila: r => `<td class="id">${esc(r[0])}</td><td>${esc(r[1])}</td><td class="wrap">${esc(r[2])}</td><td class="wrap">${esc(r[3])}</td>`,
    detalle: r => `<h2 class="th-card__title">${esc(r[0])} · ${esc(r[1])}</h2>${campo('Características', r[2])}${campo('Tablas ALG', r[3])}
      ${campo('Pruebas E2E que lo usan', uniq(E2E.filter(p => String(p.datos).includes(r[0])).map(p => p.ciclo)).join(', ') || 'Ninguna')}`,
  },
};
function txt(q, ...campos) { if (!q) return true; const s = q.toLowerCase(); return campos.some(c => String(c ?? '').toLowerCase().includes(s)); }
const campo = (t, v) => v ? `<h3>${esc(t)}</h3><p>${esc(v)}</p>` : '';
function fichaCU(c, conPasos) {
  return `<h2 class="th-card__title">${esc(c.id)}</h2><p class="muted">${esc(c.negocio)} · ${esc(c.idn1)} ${esc(c.n1)}</p>
    <div class="chips">${st(c.prioridad)}<span class="th-status th-status--neutro">${esc(c.clase)}</span>${c.ciclo ? `<span class="th-status th-status--info">${esc(c.ciclo)}${c.regr ? ' + regresión' : ''}</span>` : ''}${c.v0 ? '<span class="th-status th-status--ok">En script v0</span>' : ''}</div>
    ${campo('Acción / funcionalidad', c.accion)}${campo('Escenario', c.escenario)}${campo('Detalle del caso', c.detalle)}
    ${conPasos ? campo('Precondiciones', c.precond) + campo('Pasos', c.pasos) : ''}${campo('Resultado esperado', c.resultado)}
    ${campo('Responsable del caso', c.responsable)}${campo('Uso en ALG 2025', c.vol ? nf.format(c.vol) + ' transacciones de la acción' : '')}${campo('Evidencia ALG', c.evidencia)}${campo('Tablas ALG', c.tablas)}`;
}
function fichaE2E(cid) {
  const e = E2EN[cid];
  return `<h2 class="th-card__title">${esc(cid)} · ${esc(e.nombre)}</h2><div class="chips"><span class="th-status th-status--info">${esc(e.negocio)}</span></div>
    <h3>Pasos</h3><ul class="list">${e.pasos.map(p => `<li><b>${esc(p.id)}</b><span>${esc(p.accion)} ${st(estEjec('E2E-' + p.id))}</span></li>`).join('')}</ul>
    <p class="meta">Los pasos se registran uno por uno en Ciclos E2E; acá se registra el resultado del ciclo completo.</p>`;
}
function formulario(col, key, estados, r, boton, ejec, ctx, conforme) {
  r = r || {};
  const dis = S.db ? '' : ' disabled';
  return `<div class="form" data-col="${col}" data-key="${esc(key)}">
    <div class="th-field"><span class="th-label">Estado</span><div class="th-segmented" role="group" aria-label="Estado">${estados.map(e => `<button type="button" data-est="${esc(e)}" aria-pressed="${(r.estado || 'Pendiente') === e}">${esc(e)}</button>`).join('')}</div></div>
    ${ejec ? `<label class="th-field"><span class="th-label">Nº de comprobante o evidencia</span><input class="th-input" data-c="evidencia" value="${esc(r.evidencia)}"${dis}></label>
    <label class="th-field"><span class="th-label">Nº de defecto</span><input class="th-input" data-c="defecto" value="${esc(r.defecto)}"${dis}></label>` : ''}
    ${conforme ? `<label class="th-check"><input type="checkbox" data-c="conforme"${r.conforme ? ' checked' : ''}${dis}> Conforme el usuario clave</label>` : ''}
    <label class="th-field"><span class="th-label">Observaciones</span><textarea class="th-textarea" data-c="obs"${dis}>${esc(r.obs)}</textarea></label>
    <div class="acciones"><button class="th-btn th-btn--primario" data-act="guardar"${dis}>${esc(boton)}</button>
    ${ejec && ctx ? `<button class="th-btn th-btn--secundario" data-act="nuevo-def" data-ciclo="${esc(ctx.ciclo)}" data-caso="${esc(ctx.id)}" data-neg="${esc(ctx.negocio)}" data-n1="${esc(ctx.idn1)}"${dis}>Registrar defecto</button>` : ''}</div>
    <p class="meta">${S.db ? esc(quien(S[col][key])) : 'Solo consulta: para registrar resultados abrí la app publicada en Claude.'}</p></div>`;
}
function formDefecto(d) {
  d = d || {};
  const dis = S.db ? '' : ' disabled';
  const s1 = (c, l, ops) => `<label class="th-field"><span class="th-label">${l}</span><select class="th-select" data-c="${c}"${dis}>${ops.map(o => `<option${o === (d[c] || '') ? ' selected' : ''}>${esc(o)}</option>`).join('')}</select></label>`;
  const i1 = (c, l) => `<label class="th-field"><span class="th-label">${l}</span><input class="th-input" data-c="${c}" value="${esc(d[c])}"${dis}></label>`;
  return `<h2 class="th-card__title">${d.k ? esc(d.k) : 'Nuevo defecto'}</h2>
    <div class="form" data-col="def" data-key="${esc(d.k || '')}" style="border-top:0;margin-top:8px;padding-top:0">
    <div class="th-grid th-grid--2">${s1('ciclo', 'Ciclo', ['IT1', 'IT2', 'IT3', 'UAT1', 'UAT2', 'Hypercare'])}${s1('severidad', 'Severidad', SEV)}${i1('caso', 'ID de caso o paso')}${s1('negocio', 'Negocio', PLAN.negocios)}
    ${s1('estado', 'Estado', EST_DEF)}${i1('asignado', 'Asignado a')}</div>
    <label class="th-field"><span class="th-label">Descripción</span><textarea class="th-textarea" data-c="descripcion"${dis}>${esc(d.descripcion)}</textarea></label>
    <label class="th-field"><span class="th-label">Pasos para reproducir</span><textarea class="th-textarea" data-c="pasos"${dis}>${esc(d.pasos)}</textarea></label>
    <div class="acciones"><button class="th-btn th-btn--primario" data-act="guardar-def"${dis}>Guardar defecto</button></div>
    <p class="meta">${d.fecha ? esc(quien(d)) : 'Severidad: Crítica bloquea un proceso o da datos fiscales/contables incorrectos; Alta da importes, kilos o stock incorrectos.'}</p></div>`;
}

function vistaLista(v) {
  const L = LISTAS[v], f = (S.f[v] ||= {});
  return `${S.soloConsulta ? avisoHtml() : ''}<section class="th-card toolbar-card"><div class="th-toolbar">${L.filtros(f).join('')}
    <div class="th-toolbar__actions">${v === 'defectos' ? `<button class="th-btn th-btn--primario" data-act="nuevo-def"${S.db ? '' : ' disabled'}><svg class="th-icon"><use href="#i-mas"/></svg>Nuevo defecto</button>` : ''}<button class="th-btn th-btn--secundario" data-act="limpiar">Limpiar</button></div></div></section>
    <div class="th-split"><div id="lst"></div><aside class="th-card det" id="det" aria-live="polite"></aside></div>`;
}
function dibujarLista() {
  const v = S.vista, L = LISTAS[v]; if (!L) return;
  const f = S.f[v] || {}, filas = L.filas(f), p = Math.min(S.pag[v] || 0, Math.max(0, Math.ceil(filas.length / PAG) - 1));
  S.pag[v] = p;
  const sl = S.sel[v], vis = filas.slice(p * PAG, p * PAG + PAG);
  $('#lst').innerHTML = filas.length ? `<div class="th-table-wrap"><table class="th-table"><thead><tr>${L.cab.map(c => `<th>${esc(c)}</th>`).join('')}</tr></thead>
    <tbody>${vis.map(r => `<tr data-k="${esc(L.clave(r))}" tabindex="0"${L.clave(r) === sl ? ' class="sel"' : ''}>${L.fila(r)}</tr>`).join('')}</tbody></table>
    <div class="th-table__footer">Mostrando ${nf.format(p * PAG + 1)}–${nf.format(p * PAG + vis.length)} de ${nf.format(filas.length)}
    <div class="th-pager"><button class="th-btn th-btn--secundario th-btn--sm" data-act="pag" data-d="-1"${p ? '' : ' disabled'}>Anterior</button><button class="th-btn th-btn--secundario th-btn--sm" data-act="pag" data-d="1"${(p + 1) * PAG < filas.length ? '' : ' disabled'}>Siguiente</button></div></div></div>`
    : `<div class="th-table-wrap"><div class="th-empty"><strong>No hay resultados</strong>${esc(L.vacio || 'Probá con otros filtros o tocá Limpiar.')}</div></div>`;
}
function refrescarDetalle(forzar) {
  const v = S.vista, L = LISTAS[v], det = $('#det'); if (!L || !det) return;
  if (!forzar && det.contains(document.activeElement) && document.activeElement !== det) return;
  if (v === 'defectos' && S.nuevoDef) { det.innerHTML = formDefecto(S.nuevoDef); return; }
  const k = S.sel[v];
  const r = k != null && (v === 'defectos' ? S.def[k] : L.filas({}).find(x => String(L.clave(x)) === String(k)));
  det.innerHTML = r ? L.detalle(r) : `<div class="th-empty"><strong>Elegí una fila</strong>El detalle y el registro aparecen acá.</div>`;
}
const avisoHtml = () => `<div class="th-alert th-alert--info mb" role="status"><svg class="th-icon"><use href="#i-info"/></svg>Modo consulta: esta copia no está conectada a la base compartida, así que se puede ver todo pero no registrar resultados.</div>`;

// ---------------------------------------------------------------- pantallas
function contar() {
  const ejecIT = IT.filter(r => estEjec(r.key) !== 'Pendiente').length, okIT = IT.filter(r => estEjec(r.key) === 'OK').length;
  const ejecU = UAT.filter(u => estEjec('UAT-' + u.id) !== 'Pendiente').length, okU = UAT.filter(u => estEjec('UAT-' + u.id) === 'OK').length;
  const val = CU.filter(c => estVal(c.id) === 'Validado').length, mod = CU.filter(c => estVal(c.id) === 'Modificar').length;
  const ab = Object.values(S.def).filter(d => !['Cerrado', 'Rechazado'].includes(d.estado));
  return { ejecIT, okIT, ejecU, okU, val, mod, ab, crit: ab.filter(d => d.severidad === 'Crítica' || d.severidad === 'Alta').length };
}
function vInicio() {
  const c = contar(), P = PLAN, h = hoy();
  const hitos = P.tareas.filter(t => t.tipo === 'Hito' && dnum(t.fin) >= h).slice(0, 6);
  const negs = uniq(IT.map(r => r.negocio));
  const bars = negs.map(n => { const rs = IT.filter(r => r.negocio === n), e = rs.filter(r => estEjec(r.key) !== 'Pendiente').length, o = rs.filter(r => estEjec(r.key) === 'OK').length;
    return `<div class="bar"><span>${esc(n)}</span><span class="bar__track"><span class="bar__fill" style="width:${(e / rs.length * 100).toFixed(1)}%"></span><span class="bar__ok" style="width:${(o / rs.length * 100).toFixed(1)}%"></span></span><span class="bar__num">${nf.format(e)} / ${nf.format(rs.length)}</span></div>`; }).join('');
  return `${S.soloConsulta ? avisoHtml() : ''}<div class="th-kpis mb">
    <div class="th-kpi"><div class="th-kpi__label">Casos de uso validados</div><div class="th-kpi__value">${nf.format(c.val)} <small class="muted">de ${nf.format(CU.length)}</small></div><div class="th-kpi__trend">${nf.format(c.mod)} a modificar</div></div>
    <div class="th-kpi"><div class="th-kpi__label">Pruebas IT ejecutadas</div><div class="th-kpi__value">${pf(c.ejecIT / IT.length)}</div><div class="th-kpi__trend${c.okIT ? ' is-up' : ''}">${nf.format(c.okIT)} OK de ${nf.format(IT.length)}</div></div>
    <div class="th-kpi"><div class="th-kpi__label">Pruebas UAT ejecutadas</div><div class="th-kpi__value">${pf(c.ejecU / UAT.length)}</div><div class="th-kpi__trend${c.okU ? ' is-up' : ''}">${nf.format(c.okU)} OK de ${nf.format(UAT.length)}</div></div>
    <div class="th-kpi"><div class="th-kpi__label">Defectos abiertos</div><div class="th-kpi__value">${nf.format(c.ab.length)}</div><div class="th-kpi__trend${c.crit ? ' is-down' : ''}">${nf.format(c.crit)} críticos o altos</div></div></div>
    <div class="th-split"><div class="th-stack">
      <section class="th-card"><div class="th-card__header"><div><h2 class="th-card__title">Avance de pruebas IT por negocio</h2><p class="th-card__subtitle">Pruebas ejecutadas sobre el total del negocio (incluye regresión y ciclos E2E).</p></div></div>
        <div class="bars">${bars}</div><div class="legend"><span><i style="background:var(--verde-principal)"></i>OK</span><span><i style="background:var(--teal)"></i>Ejecutadas con otro resultado</span><span><i style="background:var(--superficie-tenue)"></i>Pendientes</span></div></section>
      <section class="th-card"><div class="th-card__header"><h2 class="th-card__title">Hallazgos del relevamiento de ALG</h2></div><ul class="list">${P.hallazgos.slice(0, 7).map(x => `<li><b>${esc(x[0])}</b><span>${esc(x[1])}</span></li>`).join('')}</ul></section>
    </div><aside class="th-stack">
      <div class="th-highlight"><div class="th-highlight__label">Salida en vivo objetivo</div><div class="th-highlight__value">${fd(P.objetivo)}</div>
        <div class="th-highlight__sub">El plan llega el ${fd(P.salida_plan)}: ${String(P.holgura_sem).replace('.', ',')} semanas de holgura</div></div>
      <section class="th-card"><div class="th-card__header"><h2 class="th-card__title">Próximos hitos</h2></div><ul class="list">${hitos.map(t => `<li><b>${fd(t.fin)}</b><span>${esc(t.nombre.replace(/^Hito H\d: /, ''))}</span></li>`).join('')}</ul></section>
      <section class="th-card"><div class="th-card__header"><h2 class="th-card__title">Ciclos de prueba</h2></div><ul class="list">${P.ciclos.map(x => `<li><b>${esc(x.id)}</b><span>${fd(x.ini)} al ${fd(x.fin)} · ${esc(x.nombre)}</span></li>`).join('')}</ul></section>
    </aside></div>`;
}
const ESTT = ['Pendiente', 'En curso', 'Terminada', 'Atrasada', 'Bloqueada'];
const selEst = (k, ops, def) => `<select data-est-k="${esc(k)}" aria-label="Estado"${S.db ? '' : ' disabled'}>${ops.map(o => `<option${o === estGen(k, def) ? ' selected' : ''}>${esc(o)}</option>`).join('')}</select>`;
function vPlan() {
  const T = PLAN.tareas, a = dnum(PLAN.inicio), b = Math.max(...T.map(t => dnum(t.fin))) + 7, tot = b - a, pc = d => ((d - a) / tot * 100).toFixed(2);
  const meses = []; { const d0 = new Date(PLAN.inicio + 'T12:00:00'); for (let y = d0.getFullYear(), m = d0.getMonth(); ; m++) { const d = Date.UTC(y, m, 1) / 864e5; if (d > b) break; if (d >= a) meses.push([d, new Date(Date.UTC(y, m, 1)).toLocaleDateString('es-AR', { month: 'short', timeZone: 'UTC' }) + (new Date(Date.UTC(y, m, 1)).getUTCMonth() === 0 ? ' ' + new Date(Date.UTC(y, m, 1)).getUTCFullYear() : '')]); } }
  const h = hoy(), lineaHoy = h >= a && h <= b ? `<span class="gl" style="left:${pc(h)}%;border-left:2px solid var(--rojo)"></span>` : '';
  const grid = meses.map(m => `<span class="gl" style="left:${pc(m[0])}%"></span>`).join('') + lineaHoy;
  const filas = T.map(t => { const i = dnum(t.ini), f = dnum(t.fin);
    const marca = t.tipo === 'Hito' ? `<span class="hito" style="left:${pc(f + 1)}%" title="${esc(fd(t.fin))}"></span>` : `<span class="gb" style="left:${pc(i)}%;width:${((f - i + 1) / tot * 100).toFixed(2)}%" title="${esc(fd(t.ini) + ' – ' + fd(t.fin))}"></span>`;
    return `<tr class="${t.tipo === 'Fase' ? 'fase' : ''}"><td class="id">${esc(t.id)}</td><td class="wrap">${esc(t.nombre)}${t.entregable ? `<div class="muted">${esc(t.entregable)}</div>` : ''}</td><td>${esc(t.resp || '')}</td><td class="num">${fd(t.ini)}</td><td class="num">${fd(t.fin)}</td>
      <td>${t.tipo === 'Tarea' ? selEst('tarea-' + t.id, ESTT, 'Pendiente') : ''}</td><td class="tl">${grid}${marca}</td></tr>`; }).join('');
  return `${S.soloConsulta ? avisoHtml() : ''}<div class="th-kpis mb">
    <div class="th-kpi"><div class="th-kpi__label">Inicio del proyecto</div><div class="th-kpi__value">${fd(PLAN.inicio)}</div></div>
    <div class="th-kpi"><div class="th-kpi__label">Salida según el plan</div><div class="th-kpi__value">${fd(PLAN.salida_plan)}</div></div>
    <div class="th-kpi"><div class="th-kpi__label">Salida objetivo</div><div class="th-kpi__value">${fd(PLAN.objetivo)}</div><div class="th-kpi__trend is-up">${String(PLAN.holgura_sem).replace('.', ',')} semanas de holgura</div></div>
    <div class="th-kpi"><div class="th-kpi__label">Tareas terminadas</div><div class="th-kpi__value">${nf.format(T.filter(t => t.tipo === 'Tarea' && estGen('tarea-' + t.id, '') === 'Terminada').length)} <small class="muted">de ${nf.format(T.filter(t => t.tipo === 'Tarea').length)}</small></div></div></div>
    <div class="th-table-wrap"><table class="th-table plain gantt"><thead><tr><th>ID</th><th>Fase / tarea</th><th>Responsable</th><th>Inicio</th><th>Fin</th><th>Estado</th><th class="tl">${meses.map(m => `<span class="m" style="left:${pc(m[0])}%">${esc(m[1])}</span>`).join('')}</th></tr></thead><tbody>${filas}</tbody></table></div>
    <p class="muted" style="margin-top:10px">Fechas de ejemplo (inicio 04/01/2027). Para cambiarlas, modificá Parámetros en la planilla del plan y volvé a exportar. Línea roja: hoy.</p>`;
}
const tablaSimple = (cab, filas, extra) => `<div class="th-table-wrap mb"><table class="th-table plain"><thead><tr>${cab.map(c => `<th>${esc(c)}</th>`).join('')}${extra ? `<th>${esc(extra.titulo)}</th>` : ''}</tr></thead><tbody>${filas.map((r, i) => `<tr>${r.map((v, j) => `<td class="${j === 0 ? 'id' : (String(v).length > 40 ? 'wrap' : '')}">${esc(v)}</td>`).join('')}${extra ? `<td>${extra.celda(r, i)}</td>` : ''}</tr>`).join('')}</tbody></table></div>`;
function vImplementacion() {
  const P = PLAN, V = P.vol, max = Math.max(...V.meses);
  const meses = V.meses.map((n, i) => `<div><span class="num">${nf.format(Math.round(n / 1000))} mil</span><span class="b ${[3, 4, 5, 11].includes(i) ? 'hi' : [9, 10].includes(i) ? 'lo' : ''}" style="height:${(n / max * 120).toFixed(0)}px"></span>${esc(P.meses[i])}</div>`).join('');
  return `${S.soloConsulta ? avisoHtml() : ''}<h2 class="th-section-title">Estrategia de salida</h2>${tablaSimple(['Aspecto', 'Definición propuesta', 'Fundamento', 'Decide'], P.estrategia)}
    <section class="th-card mb"><div class="th-card__header"><div><h2 class="th-card__title">Ventana de salida: transacciones de negocio por mes en ALG (2025)</h2>
      <p class="th-card__subtitle">Rojo: cosecha gruesa y diciembre, no recomendados. Verde: octubre y noviembre, recomendados. Los días 27 a 31 concentran el ${pf(V.fin_de_mes_pct)} del volumen del año.</p></div></div>
      <div class="months">${meses}</div></section>
    <h2 class="th-section-title">Criterios Go / No-Go</h2>${tablaSimple(['Criterio', 'Umbral', 'Responsable'], P.gng, { titulo: 'Estado', celda: (r, i) => selEst('gng-' + i, ['Pendiente', 'Cumple', 'No cumple'], 'Pendiente') })}
    <h2 class="th-section-title">Contingencia y vuelta atrás</h2>${tablaSimple(['Situación', 'Acción', 'Decide'], P.contingencia)}
    <h2 class="th-section-title">Migración de datos</h2>${tablaSimple(['ID', 'Tipo', 'Objeto', 'Responsable', 'Tablas ALG de origen', 'MB', 'Criterio', 'Validación'], P.migracion, { titulo: 'Estado', celda: r => selEst('mig-' + r[0], ['Pendiente', 'En curso', 'Conciliado', 'Con diferencias'], 'Pendiente') })}
    <h2 class="th-section-title">Cutover y soporte post-salida (D = ${fd(P.objetivo)})</h2>${tablaSimple(['ID', 'Etapa', 'Momento', 'Fecha', 'Actividad', 'Responsable'], P.cutover.map(r => [r[0], r[1], r[2], fd(r[3]), r[4], r[5]]), { titulo: 'Estado', celda: r => selEst('cut-' + r[0], ['Pendiente', 'En curso', 'Hecho', 'Con problemas'], 'Pendiente') })}`;
}
function vEstrategia() {
  const P = PLAN, n = c => IT.filter(r => r.ciclo === c).length, nu = c => UAT.filter(u => u.ciclo === c).length;
  return `<h2 class="th-section-title">IT y UAT</h2>${tablaSimple(['Aspecto', 'IT - Pruebas integrales', 'UAT - Aceptación de usuarios'], P.estrategia_pruebas)}
    <h2 class="th-section-title">Ciclos</h2>${tablaSimple(['Ciclo', 'Nombre', 'Inicio', 'Fin', 'Pruebas'], P.ciclos.map(c => [c.id, c.nombre, fd(c.ini), fd(c.fin), nf.format(c.id.startsWith('IT') ? n(c.id) : nu(c.id))]))}
    <h2 class="th-section-title">Severidad de defectos</h2>${tablaSimple(['Severidad', 'Definición', 'Respuesta', 'Solución', 'Impide salir'], P.severidad)}
    <h2 class="th-section-title">Circuito de un defecto</h2>${tablaSimple(['Estado', 'Qué pasa'], P.circuito)}
    <h2 class="th-section-title">Interfaces a probar en IT2</h2>${tablaSimple(['Interfaz', 'Sentido', 'Qué se prueba', 'Ciclo E2E / prueba'], P.interfaces)}
    <h2 class="th-section-title">Volumen y rendimiento en IT3 (referencia ALG 2025)</h2>${tablaSimple(['Prueba', 'Referencia ALG 2025', 'Cómo se prueba', 'Criterio de aceptación'], P.rendimiento)}`;
}
function vRiesgos() {
  return `${S.soloConsulta ? avisoHtml() : ''}${tablaSimple(['ID', 'Riesgo', 'Probabilidad', 'Impacto', 'Mitigación', 'Responsable'], PLAN.riesgos, { titulo: 'Estado', celda: r => selEst('riesgo-' + r[0], ['Abierto', 'Mitigado', 'Cerrado', 'Materializado'], 'Abierto') })}`;
}

const VISTAS = {
  inicio: ['ALG CORE', 'Inicio', vInicio], catalogo: ['Casos de uso', 'Catálogo de casos de uso'], procesos: ['Casos de uso', 'Procesos N1'],
  'pruebas-it': ['Scripts de prueba', 'Pruebas IT'], e2e: ['Scripts de prueba', 'Ciclos E2E'], uat: ['Scripts de prueba', 'Pruebas UAT'],
  defectos: ['Scripts de prueba', 'Defectos'], datos: ['Scripts de prueba', 'Datos de prueba'],
  plan: ['Plan', 'Plan de trabajo', vPlan], implementacion: ['Plan', 'Implementación', vImplementacion], estrategia: ['Plan', 'Estrategia de pruebas', vEstrategia], riesgos: ['Plan', 'Riesgos', vRiesgos],
};
function refrescarVista(completa) {
  if (!PLAN) return;
  let v = location.hash.slice(1); if (!VISTAS[v]) v = 'inicio';
  const cambio = v !== S.vista; S.vista = v;
  const [g, t, fn] = VISTAS[v];
  $('#bc-grupo').textContent = g; $('#bc-pag').textContent = t; $('#titulo').textContent = t; document.title = `${t} · ALG CORE`;
  document.querySelectorAll('.th-nav .th-nav__link[href]').forEach(a => { const act = a.getAttribute('href') === '#' + v; if (act) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
  document.querySelectorAll('.th-nav__group > .th-nav__link').forEach(b => b.classList.toggle('is-parent-active', !!b.parentElement.querySelector('[aria-current="page"]')));
  if (LISTAS[v]) {
    if (cambio || completa || !$('#lst')) { main.innerHTML = vistaLista(v); refrescarDetalle(true); }
    else refrescarDetalle(false);
    dibujarLista();
  } else if (cambio || completa || !main.contains(document.activeElement) || document.activeElement === document.body) {
    const y = window.scrollY; main.innerHTML = fn(); if (!cambio) window.scrollTo(0, y);
  }
  if (cambio) window.scrollTo(0, 0);
}

// ---------------------------------------------------------------- eventos
main.addEventListener('input', e => {
  const el = e.target.closest('[data-f="q"]'); if (!el) return;
  (S.f[S.vista] ||= {}).q = el.value; S.pag[S.vista] = 0; dibujarLista();
});
main.addEventListener('change', async e => {
  const f = e.target.closest('select[data-f]');
  if (f) { const ff = (S.f[S.vista] ||= {}); ff[f.dataset.f] = f.value; if (f.dataset.f === 'negocio') delete ff.idn1; S.pag[S.vista] = 0; main.innerHTML = vistaLista(S.vista); refrescarDetalle(true); dibujarLista(); return; }
  const es = e.target.closest('select[data-est-k]');
  if (es) { await guardar('est', es.dataset.estK, { estado: es.value }); }
});
function elegir(tr) {
  S.sel[S.vista] = tr.dataset.k; S.nuevoDef = null;
  document.querySelectorAll('#lst tr.sel').forEach(x => x.classList.remove('sel')); tr.classList.add('sel');
  refrescarDetalle(true);
  if (window.matchMedia('(max-width:1100px)').matches) $('#det').scrollIntoView({ behavior: 'smooth', block: 'start' });
}
main.addEventListener('keydown', e => { const tr = e.target.closest('#lst tbody tr'); if (tr && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); elegir(tr); } });
main.addEventListener('click', async e => {
  const tr = e.target.closest('#lst tbody tr'); if (tr) { elegir(tr); return; }
  const seg = e.target.closest('.th-segmented button[data-est]');
  if (seg) { seg.parentElement.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b === seg))); return; }
  const b = e.target.closest('[data-act]'); if (!b) return;
  const act = b.dataset.act;
  if (act === 'limpiar') { S.f[S.vista] = {}; S.pag[S.vista] = 0; main.innerHTML = vistaLista(S.vista); refrescarDetalle(true); dibujarLista(); }
  else if (act === 'pag') { S.pag[S.vista] = (S.pag[S.vista] || 0) + Number(b.dataset.d); dibujarLista(); $('#lst').scrollIntoView({ block: 'start' }); }
  else if (act === 'ver-cu') { S.f.catalogo = { negocio: b.dataset.neg, idn1: b.dataset.n1 }; S.pag.catalogo = 0; location.hash = 'catalogo'; }
  else if (act === 'guardar') {
    const fm = b.closest('.form'), data = { estado: (fm.querySelector('[aria-pressed="true"]') || {}).dataset?.est || 'Pendiente' };
    fm.querySelectorAll('[data-c]').forEach(x => { data[x.dataset.c] = x.type === 'checkbox' ? x.checked : x.value.trim(); });
    b.disabled = true; const ok = await guardar(fm.dataset.col, fm.dataset.key, data); b.disabled = false;
    if (ok) { dibujarLista(); refrescarDetalle(true); }
  }
  else if (act === 'nuevo-def') {
    S.nuevoDef = { ciclo: b.dataset.ciclo || 'IT1', caso: b.dataset.caso || '', negocio: b.dataset.neg || PLAN.negocios[0], severidad: 'Media', estado: 'Nuevo' };
    if (S.vista !== 'defectos') location.hash = 'defectos'; else refrescarDetalle(true);
  }
  else if (act === 'guardar-def') {
    const fm = b.closest('.form'), data = {};
    fm.querySelectorAll('[data-c]').forEach(x => { data[x.dataset.c] = x.value.trim(); });
    if (!data.descripcion) { toast('Escribí la descripción del defecto.', true); return; }
    let key = fm.dataset.key;
    if (!key) { const n = Math.max(0, ...Object.keys(S.def).map(k => +String(k).replace(/\D/g, '') || 0)) + 1; key = 'DEF-' + String(n).padStart(4, '0'); }
    b.disabled = true; const ok = await guardar('def', key, data); b.disabled = false;
    if (ok) { S.nuevoDef = null; S.sel.defectos = key; dibujarLista(); refrescarDetalle(true); }
  }
});
window.addEventListener('hashchange', () => refrescarVista(true));

cargar().then(() => { refrescarVista(true); conectar(); })
  .catch(err => { main.innerHTML = `<div class="th-alert th-alert--error" role="alert">No se pudieron cargar los datos (${esc(err && err.message || err)}). Recargá la página.</div>`; });
}

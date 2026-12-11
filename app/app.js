/* ALG CORE · Casos de uso, scripts de prueba y plan (Tomás Hnos.)
   Datos fijos: data/*.json (exportados de las planillas con scripts/04_exportar_app.py).
   Registros (val: validación de casos, ejec: ejecución de pruebas, def: defectos, est: estados del plan,
   cun: casos de uso agregados a mano, que se suman al catálogo, a las pruebas IT y a UAT).
   La misma página funciona de tres maneras:
     - servidor propio (server/): ingreso con Microsoft o contraseña, API en api/*, roles admin / usuario;
     - artefacto de Claude con base compartida (window.claude);
     - archivos estáticos: solo consulta. */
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
// Los responsables vienen como "Ana / Juan" (y en UAT, separados por coma): el filtro trabaja por persona.
const personas = t => String(t ?? '').split(/[\/,]/).map(x => x.trim()).filter(x => x && x !== '(a definir)');
const deUC = (uc, ...textos) => !uc || textos.some(t => personas(t).includes(uc));
const PAG = 50;

const EST_EJEC = ['Pendiente', 'OK', 'Error', 'Bloqueado', 'N/A'];
const EST_VAL = ['Pendiente', 'Validado', 'Modificar', 'No aplica'];
const EST_DEF = ['Nuevo', 'Asignado', 'Resuelto', 'Re-test', 'Cerrado', 'Rechazado'];
const SEV = ['Crítica', 'Alta', 'Media', 'Baja'];
const CLS = { 'A confirmar por el usuario': 'aviso', 'Fuera de alcance por defecto': 'neutro', OK: 'ok', Validado: 'ok', Cerrado: 'ok', Terminada: 'ok', Cumple: 'ok', Hecho: 'ok', Conciliado: 'ok', Mitigado: 'ok', Aceptado: 'ok',
  Error: 'error', 'No cumple': 'error', Rechazado: 'neutro', Atrasada: 'error', Bloqueada: 'error', 'Con problemas': 'error', 'Con diferencias': 'error', Materializado: 'error',
  Bloqueado: 'aviso', Modificar: 'aviso', 'En curso': 'info', Asignado: 'info', Resuelto: 'info', 'Re-test': 'info', Nuevo: 'aviso',
  Crítica: 'error', Alta: 'error', Media: 'aviso', Baja: 'neutro', 'Sin evidencia ALG': 'neutro', Abierto: 'aviso' };
const st = (v) => `<span class="th-status th-status--${CLS[v] || 'neutro'}">${esc(v || 'Pendiente')}</span>`;

const S = { modo: '', db: null, user: null, uid: '', names: {}, val: {}, ejec: {}, def: {}, est: {}, cun: {}, cunTxt: '{}', f: {}, pag: {}, sel: {}, nuevoDef: null, editCU: null, vista: '',
  token: '', yo: null, sso: null, plancfg: {}, plancfgTxt: '{}', borr: null, usuarios: null, ssoCfg: null, dirRes: [] };
const esAdmin = () => S.modo === 'api' && S.yo && S.yo.rol === 'admin';
// ¿Puede registrar en esta colección? En el servidor, los estados del plan (est) son solo de administradores.
const puede = col => S.modo === 'api' ? !!S.yo && (col !== 'est' || esAdmin()) : !!S.db;
const desh = col => puede(col) ? '' : ' disabled';
// Un caso agregado a mano lo cambia quien lo cargó o un administrador (en el artefacto de Claude, cualquiera con base).
const puedeEditarCU = c => S.modo === 'api' ? !!S.yo && (esAdmin() || c.autor === S.yo.id) : !!S.db;
const conRegistro = () => !!S.db || S.modo === 'api';
const main = $('#main');

function toast(msg, err) {
  const t = document.createElement('div'); t.className = 'th-toast' + (err ? ' err' : ''); t.setAttribute('role', 'status'); t.textContent = msg;
  document.body.appendChild(t); setTimeout(() => t.remove(), err ? 6000 : 2500);
}
const objs = j => j.filas.map(r => Object.fromEntries(j.campos.map((c, i) => [c, r[i]])));

// ---------------------------------------------------------------- datos
let CU_BASE = [], UAT_BASE = [], CU_ANUL = [], CU = [], PROC = [], E2E = [], UAT = [], DATOS = null, PLAN = null, PLAN_BASE = null, BASE_IDX = {}, IT = [], CUX = {}, E2EN = {}, UCLAVES = [], LIDER_N1 = {};
async function cargar() {
  const nombres = ['cu', 'procesos', 'e2e', 'uat', 'datos', 'plan'];
  let listos = 0;
  const res = await Promise.all(nombres.map(n => fetch(`data/${n}.json`, S.token ? { headers: { Authorization: 'Bearer ' + S.token } } : undefined).then(r => { if (!r.ok) throw new Error(n); return r.json(); })
    .then(j => { listos++; $('#carga') && ($('#carga').textContent = `Cargando datos… ${listos} de ${nombres.length}`); return j; })));
  const [cu, pr, e2e, uat, datos, plan] = res;
  CU_BASE = objs(cu); PROC = objs(pr); UAT_BASE = objs(uat); DATOS = datos; PLAN_BASE = plan;
  BASE_IDX = Object.fromEntries(plan.tareas.map(t => [t.id, t])); PLAN = calcPlan(plan, S.plancfg);
  E2E = e2e.filas.map(r => ({ id: r[0], ciclo: r[1], nombre: r[2], negocio: e2e.negocio_app[r[3]] || r[3], paso: r[4], idn1: r[5], n1: r[6], rol: r[7], accion: r[8], datos: r[9], resultado: r[10], control: r[11] }));
  E2E.forEach(p => { (E2EN[p.ciclo] ||= { nombre: p.nombre, negocio: p.negocio, pasos: [] }).pasos.push(p); });
  LIDER_N1 = Object.fromEntries(PROC.map(p => [String(p['id N1']), p['Líder']]));
  armarCasos();
}
// Catálogo, pruebas IT y UAT = lo exportado de las planillas + los casos agregados a mano (registros cun).
function casoManual(k, r) {
  const p = PROC.find(x => String(x['id N1']) === r.idn1) || {};
  return { id: k, negocio: p.Negocio || '', n0: p['Nivel 0'] || '', idn1: r.idn1, n1: p['Nivel 1'] || '', accion: r.accion, variables: r.variables || '', escenario: r.escenario,
    detalle: r.detalle || '', resultado: r.resultado, responsable: r.responsable || '', clase: r.clase || 'Puntual', prioridad: r.prioridad || 'Media', vol: 0, evidencia: '', tablas: '',
    v0: false, pv: '', precond: r.precond || '', pasos: r.pasos || '', ciclo: r.ciclo || '', regr: false, uat: r.uat || '', alcance: 'En alcance',
    manual: true, anulado: !!r.anulado, autor: r.autor, autor_nombre: r.autor_nombre || '', creado: r.creado };
}
function armarCasos() {
  const man = Object.entries(S.cun || {}).map(([k, r]) => casoManual(k, r)).sort((a, b) => a.id.localeCompare(b.id, 'es', { numeric: true }));
  // Cada caso agregado va después de los casos de su proceso, para que aparezca junto a ellos en el catálogo y en IT.
  const vivos = man.filter(c => !c.anulado), porN1 = {}, ult = {};
  for (const c of vivos) (porN1[c.idn1] ||= []).push(c);
  CU_BASE.forEach((c, i) => { ult[c.idn1] = i; });
  CU = []; CU_BASE.forEach((c, i) => { CU.push(c); if (ult[c.idn1] === i && porN1[c.idn1]) { CU.push(...porN1[c.idn1]); delete porN1[c.idn1]; } });
  CU.push(...Object.values(porN1).flat()); CU_ANUL = man.filter(c => c.anulado);
  CUX = {}; for (const c of CU.concat(CU_ANUL)) CUX[c.id] = c;
  UAT = UAT_BASE.concat(man.filter(c => !c.anulado && c.uat).map(c => ({ id: c.id, origen: 'Caso agregado', ref: c.id, negocio: c.negocio, idn1: c.idn1, n1: c.n1,
    escenario: `${c.accion}: ${c.escenario}`, resultado: c.resultado, usuario: c.responsable, ciclo: c.uat })));
  IT = [];
  for (const c of CU) {
    if (c.ciclo) IT.push({ key: `${c.ciclo}-${c.id}`, ciclo: c.ciclo, id: c.id, negocio: c.negocio, idn1: c.idn1, texto: `${c.accion} · ${c.escenario}`, prioridad: c.prioridad, cu: c });
    if (c.regr) IT.push({ key: `IT3R-${c.id}`, ciclo: 'IT3', regr: true, id: c.id, negocio: c.negocio, idn1: c.idn1, texto: `Regresión · ${c.accion} · ${c.escenario}`, prioridad: c.prioridad, cu: c });
  }
  UCLAVES = uniq([...CU, ...PROC].flatMap(x => personas(x.responsable ?? x['Líder']))).sort((a, b) => a.localeCompare(b, 'es'));
  for (const [cid, e] of Object.entries(E2EN)) IT.push({ key: `IT2-${cid}`, ciclo: e.negocio === 'SS.AA.' ? 'Fuera de alcance' : 'IT2', id: cid, negocio: e.negocio, idn1: 'E2E', texto: `Ciclo E2E: ${e.nombre} (${e.pasos.length} pasos)`, prioridad: 'Alta', e2e: cid });
}

// ---------------------------------------------------------------- plan: mismas reglas que la hoja Plan de Trabajo
// Inicio = fin de la predecesora + 3 días (el lunes siguiente) + desfase en semanas; sin predecesora, inicio del
// proyecto + desfase. Fin = inicio + duración en semanas - 3 días (viernes). Hitos: duración 0, inicio = fin.
const diso = d => new Date(d * 864e5).toISOString().slice(0, 10);
function calcPlan(base, ov) {
  ov = ov || {}; const to = ov.tareas || {};
  const P = { ...base, inicio: ov.inicio || base.inicio, objetivo: ov.objetivo || base.objetivo, avisos: [] };
  const T = base.tareas.map(t => ({ ...t, ...(t.tipo !== 'Fase' ? to[t.id] || {} : {}) }));
  const idx = Object.fromEntries(T.map(t => [t.id, t])), ini = {}, fin = {}, enCurso = new Set(), i0 = dnum(P.inicio);
  const calc = t => {
    if (t.id in fin) return;
    enCurso.add(t.id);
    const dur = +t.dur || 0, des = +t.des || 0;
    let p = t.pred ? idx[t.pred] : null;
    if (t.pred && (!p || p.tipo === 'Fase')) { P.avisos.push(`${t.id}: la predecesora "${t.pred}" no existe o es una fase.`); p = null; }
    else if (p && enCurso.has(p.id)) { P.avisos.push(`${t.id}: la predecesora ${p.id} forma un circuito (una tarea termina dependiendo de sí misma).`); p = null; }
    if (p) calc(p);
    ini[t.id] = p ? fin[p.id] + (dur ? 3 : 0) + 7 * des : i0 + 7 * des;
    fin[t.id] = dur ? ini[t.id] + 7 * dur - 3 : ini[t.id];
    enCurso.delete(t.id);
  };
  T.forEach(t => { if (t.tipo !== 'Fase') calc(t); });
  T.forEach(t => { if (t.tipo !== 'Fase') { t.ini = diso(ini[t.id]); t.fin = diso(fin[t.id]); } });
  T.forEach(t => { if (t.tipo !== 'Fase') return; const h = T.filter(x => x.fase === t.id); if (!h.length) return;
    t.ini = diso(Math.min(...h.map(x => ini[x.id]))); t.fin = diso(Math.max(...h.map(x => fin[x.id]))); });
  P.tareas = T;
  if (fin.H6 != null) P.salida_plan = diso(fin.H6);  // el hito H6 es el día de la salida en vivo
  P.holgura_sem = Math.round((dnum(P.objetivo) - dnum(P.salida_plan)) / 7 * 10) / 10;
  P.cutover = base.cutover.map(r => typeof r[6] === 'number' ? [r[0], r[1], r[2], diso(dnum(P.objetivo) + r[6]), r[4], r[5], r[6]] : r);
  P.ciclos = base.ciclos.map(c => idx[c.tarea] ? { ...c, ini: idx[c.tarea].ini, fin: idx[c.tarea].fin } : c);
  return P;
}
const sem = x => String(x).replace('.', ',');

// ---------------------------------------------------------------- servidor propio: sesión y API
const TOKEN_KEY = 'algcore.token';
const almacen = tipo => ({ get: k => { try { return window[tipo].getItem(k); } catch (e) { return null; } },
  set: (k, v) => { try { if (v == null) window[tipo].removeItem(k); else window[tipo].setItem(k, v); } catch (e) {} } });
const LS = almacen('localStorage'), SS = almacen('sessionStorage');
async function api(ruta, opt = {}) {
  const r = await fetch('api/' + ruta, { method: opt.method || 'GET', cache: 'no-store',
    headers: { 'Content-Type': 'application/json', ...(S.token ? { Authorization: 'Bearer ' + S.token } : {}) },
    body: opt.body === undefined ? undefined : JSON.stringify(opt.body) });
  let j = null; try { j = await r.json(); } catch (e) { j = null; }
  if (r.status === 401 && S.yo) sesionVencida();
  if (!r.ok) { const e = new Error((j && j.error) || `El servidor respondió ${r.status}`); e.status = r.status; e.datos = j; throw e; }
  return j;
}
// La vuelta de Microsoft llega a /login#token=… (o #error=…, #sso=no_disponible): se lee y se limpia la dirección.
function leerFragmento() {
  const h = location.hash.slice(1), q = /(^|&)(token|error|sso)=/.test(h) ? Object.fromEntries(new URLSearchParams(h)) : {};
  const ruta = location.pathname.replace(/\/login\/?$/, '/');
  if (q.token || q.error || q.sso || ruta !== location.pathname) history.replaceState(null, '', ruta + (q.token || q.error || q.sso ? '#inicio' : location.hash));
  return q;
}
const ERR_LOGIN = {
  no_configurado: 'El ingreso con Microsoft no está configurado en este servidor. Entrá con usuario y contraseña o consultá con Sistemas.',
  microsoft: 'Microsoft no pudo completar el ingreso. Probá de nuevo.',
  estado_invalido: 'El intento de ingreso venció o ya se usó. Probá de nuevo.',
  sin_codigo: 'Microsoft no devolvió la autorización. Probá de nuevo.',
  sin_email: 'Tu cuenta de Microsoft no tiene un correo asociado. Consultá con Sistemas.',
  no_habilitado: 'Tu cuenta ({email}) todavía no está habilitada en ALG CORE. Pedile el alta a Sistemas.',
  desactivado: 'Tu usuario ({email}) está desactivado. Consultá con Sistemas.',
  fallo_validacion: 'No se pudo validar tu ingreso con Microsoft. Probá de nuevo; si sigue pasando, consultá con Sistemas.',
  vencida: 'Tu sesión venció. Volvé a entrar.',
};
function errorLogin(msg) { const e = $('#login-error'); e.textContent = msg || ''; e.classList.toggle('oculto', !msg); }
function pantallaLogin(frag = {}) {
  const ok = !!(S.sso && S.sso.configurado);
  // Ingreso silencioso (prompt=none) una sola vez por pestaña: si ya hay sesión de Microsoft, entra sin pedir nada.
  if (ok && !frag.error && !frag.sso && !SS.get('sso-omitir')) {
    SS.set('sso-omitir', '1'); $('#carga') && ($('#carga').textContent = 'Conectando con Microsoft…'); irAMicrosoft(true); return;
  }
  $('#login').classList.remove('oculto');
  errorLogin(frag.error ? (ERR_LOGIN[frag.error] || 'No se pudo entrar. Probá de nuevo.').replace('{email}', frag.email || 'sin correo') : '');
  const b = $('#btn-ms'); b.disabled = !ok; b.classList.toggle('oculto', !!(S.sso && S.sso.activo === false));
  b.title = ok ? '' : 'El ingreso con Microsoft no está configurado en este servidor';
  $('.login__sep').textContent = b.classList.contains('oculto') ? 'Ingresá con tu usuario y contraseña' : 'o con usuario y contraseña';
  (ok ? b : $('#form-login [name=email]')).focus();
}
async function irAMicrosoft(silencioso) {
  try { const r = await api('auth/entra/inicio' + (silencioso ? '?silencioso=1' : '')); location.assign(r.url); }
  catch (e) { $('#login').classList.remove('oculto'); errorLogin(e.message); }
}
async function entrar() {
  $('#login').classList.add('oculto'); errorLogin('');
  const y = S.yo, n = (y.nombre || y.email || '?').trim();
  $('#u-name').textContent = n; $('#u-ini').textContent = n[0].toUpperCase();
  $('#u-role').textContent = esAdmin() ? 'Administrador' : 'Usuario';
  $('#salir').classList.remove('oculto'); $('#nav-admin').classList.toggle('oculto', !esAdmin());
  try { const pc = await api('plan-config'); S.plancfg = pc || {}; S.plancfgTxt = JSON.stringify(S.plancfg); } catch (e) { S.plancfg = {}; }
  if (!PLAN_BASE) await cargar(); else PLAN = calcPlan(PLAN_BASE, S.plancfg);
  await sincronizar(true);
  refrescarVista(true);
  clearInterval(S.poll); S.poll = setInterval(() => { if (!document.hidden) sincronizar(false); }, 20000);
}
async function sincronizar(primera) {
  const est = $('#db-estado');
  try {
    const [reg, pc] = await Promise.all([api('registros'), api('plan-config')]);
    for (const c of ['val', 'ejec', 'def', 'est']) S[c] = (reg && reg[c]) || {};
    const tc = JSON.stringify((reg && reg.cun) || {});
    if (tc !== S.cunTxt) { S.cunTxt = tc; S.cun = (reg && reg.cun) || {}; armarCasos(); }
    const t = JSON.stringify(pc || {});
    if (t !== S.plancfgTxt) { S.plancfgTxt = t; S.plancfg = pc || {}; PLAN = calcPlan(PLAN_BASE, S.plancfg); }
    est.textContent = 'Datos del servidor al día'; est.className = 'th-status th-status--ok';
    if (!primera) alCambiar();
  } catch (e) { if (e.status !== 401) { est.textContent = 'Sin conexión con el servidor'; est.className = 'th-status th-status--error'; } }
}
function cerrarSesion(motivo) {
  clearInterval(S.poll); S.yo = null; S.token = ''; LS.set(TOKEN_KEY, null);
  SS.set('sso-omitir', '1'); // que no vuelva a entrar solo con la sesión de Microsoft
  $('#salir').classList.add('oculto'); $('#nav-admin').classList.add('oculto');
  $('#u-name').textContent = 'Invitado'; $('#u-ini').textContent = '·'; $('#u-role').textContent = '';
  main.innerHTML = ''; pantallaLogin(motivo ? { error: motivo } : {});
}
const sesionVencida = () => cerrarSesion('vencida');
async function iniciar() {
  const frag = leerFragmento();
  if (window.claude && typeof window.claude.use === 'function') { S.modo = 'claude'; await cargar(); refrescarVista(true); conectar(); return; }
  try { const r = await fetch('api/auth/entra/estado', { cache: 'no-store' }); if (r.ok && (r.headers.get('content-type') || '').includes('json')) S.sso = await r.json(); } catch (e) { S.sso = null; }
  if (!S.sso) { S.modo = 'static'; await cargar(); refrescarVista(true); conectar(); return; }
  S.modo = 'api';
  $('#db-estado').textContent = 'Servidor ALG CORE';
  S.token = frag.token || LS.get(TOKEN_KEY) || '';
  if (S.token) { try { S.yo = await api('auth/yo'); } catch (e) { S.yo = null; } }
  if (!S.yo) { S.token = ''; LS.set(TOKEN_KEY, null); pantallaLogin(frag); return; }
  LS.set(TOKEN_KEY, S.token); SS.set('sso-omitir', null);
  await entrar();
}
$('#btn-ms').addEventListener('click', () => { errorLogin(''); irAMicrosoft(false); });
$('#form-login').addEventListener('submit', async e => {
  e.preventDefault();
  const f = e.target, b = f.querySelector('button'); b.disabled = true; errorLogin('');
  try {
    const r = await api('auth/login', { method: 'POST', body: { email: f.email.value.trim(), password: f.password.value } });
    S.token = r.token; S.yo = await api('auth/yo'); LS.set(TOKEN_KEY, S.token); SS.set('sso-omitir', null); f.reset(); await entrar();
  } catch (err) { errorLogin(err.message); } finally { b.disabled = false; }
});
$('#salir').addEventListener('click', () => cerrarSesion());

// ---------------------------------------------------------------- base compartida (artefacto de Claude)
function docsOf(snap) {
  const arr = Array.isArray(snap) ? snap : (snap && (snap.docs || snap.items)) || [];
  return arr.map(d => { const data = typeof d.data === 'function' ? d.data() : (d.data ?? d); return { id: d.id ?? (d.ref && d.ref.id) ?? '', data: data || {} }; });
}
let redibujo = null;
function alCambiar() { clearTimeout(redibujo); redibujo = setTimeout(() => { refrescarVista(false); nombres(); }, 120); }
async function conectar() {
  const est = $('#db-estado');
  if (S.modo !== 'claude') { est.textContent = 'Solo consulta'; est.className = 'th-status th-status--neutro'; avisoSoloConsulta(); return; }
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
    for (const col of ['val', 'ejec', 'def', 'est', 'cun']) {
      try {
        db.collection(col).onSnapshot(snap => {
          clearTimeout(timer);
          const m = {}; for (const d of docsOf(snap)) m[d.data.k || d.id] = d.data;
          S[col] = m; if (col === 'cun') armarCasos(); alCambiar();
        }, err => { est.textContent = 'Error de base: ' + (err && err.message || err); est.className = 'th-status th-status--error'; });
      } catch (e) { est.textContent = 'Error de base'; est.className = 'th-status th-status--error'; }
    }
  } catch (e) { est.textContent = 'Solo consulta'; avisoSoloConsulta(); }
}
function avisoSoloConsulta() { S.soloConsulta = true; refrescarVista(true); }
async function guardar(col, key, obj) {
  if (S.modo === 'api') {
    try { const r = await api(`registros/${col}/${encodeURIComponent(key)}`, { method: 'PUT', body: obj }); S[col] = { ...S[col], [r.k || key]: r }; if (col === 'cun') armarCasos(); toast('Guardado'); return r.k || key; }
    catch (e) { toast('No se pudo guardar: ' + e.message, true); return false; }
  }
  if (!S.db) { toast('Esta copia es solo de consulta: los resultados se registran en la app publicada en Claude.', true); return false; }
  const { _nuevo, ...resto } = obj, ahora = Date.now();
  const data = { ...resto, k: key, por: S.uid || '', fecha: ahora, ...(col === 'cun' && _nuevo ? { autor: S.uid || '', creado: ahora } : {}) };
  if (col === 'cun' && !_nuevo && S.cun[key]) { data.autor = S.cun[key].autor; data.creado = S.cun[key].creado; }
  S[col] = { ...S[col], [key]: data }; if (col === 'cun') armarCasos();
  try { await S.db.collection(col).doc(sid(key)).set(data); toast('Guardado'); return key; }
  catch (e) { toast('No se pudo guardar: ' + (e && e.message || e), true); return false; }
}
async function nombres() {
  if (!S.user || !S.user.profiles) return;
  const ids = uniq(['val', 'ejec', 'def', 'est', 'cun'].flatMap(c => Object.values(S[c]).map(x => x.por))).filter(id => !(id in S.names));
  if (!ids.length) return;
  try { const ps = await S.user.profiles(ids); for (const id of ids) S.names[id] = (ps && ps[id] && ps[id].name) || ''; refrescarDetalle(); } catch (e) {}
}
const quien = r => r && r.fecha ? `Último cambio: ${S.names[r.por] || r.por_nombre || 'un usuario'}, ${fdt(r.fecha)}` : 'Sin registros todavía.';
const estEjec = k => (S.ejec[k] && S.ejec[k].estado) || 'Pendiente';
const estVal = id => (S.val[id] && S.val[id].estado) || 'Pendiente';
const estGen = (k, def) => (S.est[k] && S.est[k].estado) || def;

// ---------------------------------------------------------------- listas genéricas con filtro, tabla y detalle
const sel = (id, label, opciones, valor) => `<label class="th-field"><span class="th-label">${esc(label)}</span><select class="th-select" data-f="${id}"><option value="">Todos</option>${opciones.map(o => `<option${o === valor ? ' selected' : ''}>${esc(o)}</option>`).join('')}</select></label>`;
const selUC = f => sel('uc', 'Usuario clave', UCLAVES, f.uc);
const ucIT = r => r.e2e ? E2EN[r.e2e].pasos.map(p => LIDER_N1[p.idn1]) : [r.cu.responsable];
const buscar = (valor, ph) => `<label class="th-field"><span class="th-label">Buscar</span><input class="th-input" data-f="q" value="${esc(valor || '')}" placeholder="${esc(ph)}"></label>`;

const LISTAS = {
  catalogo: {
    filtros: f => [sel('negocio', 'Negocio', uniq(CU.map(c => c.negocio)), f.negocio), selUC(f), sel('idn1', 'Proceso N1', uniq(CU.filter(c => !f.negocio || c.negocio === f.negocio).map(c => c.idn1 + ' ' + c.n1)), f.idn1),
      sel('prioridad', 'Prioridad', ['Alta', 'Media', 'Baja', 'Sin evidencia ALG'], f.prioridad), sel('clase', 'Clase', ['Combinatorio', 'Puntual', 'Negativo / control'], f.clase),
      sel('val', 'Validación', EST_VAL, f.val), sel('alcance', 'Alcance', ['En alcance', 'A confirmar por el usuario', 'Fuera de alcance por defecto'], f.alcance), sel('origen', 'Origen', ['De la planilla', 'Sentencias SQL de ALG', 'Agregados a mano', 'Anulados'], f.origen), buscar(f.q, 'ID, acción, escenario, responsable…')],
    filas: f => (f.origen === 'Anulados' ? CU_ANUL : CU).filter(c => (!f.origen || f.origen === 'Anulados' || (f.origen === 'Sentencias SQL de ALG' ? !!c.sql : (f.origen === 'Agregados a mano') === !!c.manual)) && (!f.negocio || c.negocio === f.negocio) && deUC(f.uc, c.responsable) && (!f.idn1 || (c.idn1 + ' ' + c.n1) === f.idn1) && (!f.prioridad || c.prioridad === f.prioridad)
      && (!f.clase || c.clase === f.clase) && (!f.val || estVal(c.id) === f.val) && (!f.alcance || (c.alcance || 'En alcance') === f.alcance) && txt(f.q, c.id, c.accion, c.escenario, c.responsable, c.n1)),
    clave: c => c.id,
    cab: ['ID', 'N1', 'Acción / escenario', 'Prioridad', 'Validación'],
    fila: c => `<td class="id">${esc(c.id)}${c.manual ? ' <span class="th-status th-status--info" title="Agregado a mano">Nuevo</span>' : ''}</td><td>${esc(c.idn1)}</td><td class="wrap">${esc(c.accion)}<div class="muted">${esc(c.escenario)}</div></td><td>${st(c.prioridad)}</td><td>${c.anulado ? st('Anulado') : st(estVal(c.id))}</td>`,
    item: k => CUX[k],
    detalle: c => fichaCU(c) + accionesCU(c) + (c.anulado ? '' : formValidacion(c)),
  },
  procesos: {
    filtros: f => [sel('negocio', 'Negocio', uniq(PROC.map(p => p.Negocio)), f.negocio), selUC(f), sel('prioridad', 'Prioridad', ['Alta', 'Media', 'Baja', 'Sin evidencia ALG'], f.prioridad), buscar(f.q, 'ID, proceso, líder…')],
    filas: f => PROC.filter(p => (!f.negocio || p.Negocio === f.negocio) && deUC(f.uc, p['Líder']) && (!f.prioridad || p.Prioridad === f.prioridad) && txt(f.q, p['id N1'], p['Nivel 1'], p['Líder'])),
    clave: p => p['id N1'],
    cab: ['ID', 'Proceso N1', 'Negocio', 'Casos', 'Validados', 'Vol. ALG 2025', 'Prioridad'],
    fila: p => { const cs = CU.filter(c => c.idn1 === String(p['id N1'])); const v = cs.filter(c => estVal(c.id) === 'Validado').length;
      return `<td class="id">${esc(p['id N1'])}</td><td class="wrap">${esc(p['Nivel 1'])}</td><td>${esc(p.Negocio)}</td><td class="num">${nf.format(cs.length)}</td><td class="num">${nf.format(v)}</td><td class="num">${nf.format(+p['Vol. ALG 2025'] || 0)}</td><td>${st(p.Prioridad)}</td>`; },
    detalle: p => `<h2 class="th-card__title">${esc(p['id N1'])} · ${esc(p['Nivel 1'])}</h2><div class="chips">${st(p.Prioridad)}<span class="th-status th-status--info">${esc(p.Negocio)}</span></div>
      ${campo('Nivel 0', p['Nivel 0'])}${campo('Líder', p['Líder'])}${campo('Acciones / funcionalidades', p['Acciones / funcionalidades'])}${campo('Usuarios que registraron en ALG 2024-26 (historial, no son los responsables)', p['Usuarios ALG reales (2024-26)'])}
      ${campo('Evidencia ALG', p['Evidencia ALG'])}${campo('Tablas ALG', p['Tablas ALG'])}${campo('Observaciones', p.Observaciones)}
      <div class="acciones" style="margin-top:16px"><button class="th-btn th-btn--primario th-btn--sm" data-act="ver-cu" data-n1="${esc(p['id N1'] + ' ' + p['Nivel 1'])}" data-neg="${esc(p.Negocio)}">Ver sus casos de uso</button>
      <button class="th-btn th-btn--secundario th-btn--sm" data-act="nuevo-cu" data-idn1="${esc(p['id N1'])}"${desh('cun')}>Agregar un caso</button></div>`,
  },
  'pruebas-it': {
    filtros: f => [sel('ciclo', 'Ciclo', ['IT1', 'IT2', 'IT3', FUERA], f.ciclo), sel('negocio', 'Negocio', uniq(IT.map(r => r.negocio)), f.negocio), selUC(f), sel('prioridad', 'Prioridad', ['Alta', 'Media', 'Baja', 'Sin evidencia ALG'], f.prioridad),
      sel('estado', 'Estado', EST_EJEC, f.estado), buscar(f.q, 'ID, acción, escenario…')],
    filas: f => IT.filter(r => (!f.ciclo || r.ciclo === f.ciclo) && (!f.negocio || r.negocio === f.negocio) && deUC(f.uc, ...ucIT(r)) && (!f.prioridad || r.prioridad === f.prioridad)
      && (!f.estado || estEjec(r.key) === f.estado) && txt(f.q, r.id, r.texto)),
    clave: r => r.key,
    cab: ['ID', 'Ciclo', 'Negocio', 'N1', 'Prueba', 'Prioridad', 'Estado'],
    fila: r => `<td class="id">${esc(r.id)}</td><td>${esc(r.ciclo)}${r.regr ? ' <span class="muted">(regresión)</span>' : ''}</td><td>${esc(r.negocio)}</td><td>${esc(r.idn1)}</td><td class="wrap">${esc(r.texto)}</td><td>${st(r.prioridad)}</td><td>${st(estEjec(r.key))}</td>`,
    detalle: r => (r.e2e ? fichaE2E(r.e2e) : fichaCU(r.cu, true)) + formulario('ejec', r.key, EST_EJEC, S.ejec[r.key], 'Guardar resultado', true, r),
  },
  e2e: {
    filtros: f => [sel('ciclo', 'Ciclo', Object.keys(E2EN).map(k => `${k} ${E2EN[k].nombre}`), f.ciclo), sel('negocio', 'Negocio', uniq(E2E.map(p => p.negocio)), f.negocio), selUC(f), sel('estado', 'Estado', EST_EJEC, f.estado), buscar(f.q, 'Paso, rol, acción…')],
    filas: f => E2E.filter(p => (!f.ciclo || f.ciclo.startsWith(p.ciclo + ' ')) && (!f.negocio || p.negocio === f.negocio) && deUC(f.uc, LIDER_N1[p.idn1]) && (!f.estado || estEjec('E2E-' + p.id) === f.estado) && txt(f.q, p.id, p.rol, p.accion, p.n1)),
    clave: p => p.id,
    cab: ['Paso', 'Ciclo', 'Rol', 'Acción', 'Control', 'Estado'],
    fila: p => `<td class="id">${esc(p.id)}</td><td>${esc(p.ciclo)}</td><td>${esc(p.rol)}</td><td class="wrap">${esc(p.accion)}</td><td>${esc(p.control)}</td><td>${st(estEjec('E2E-' + p.id))}</td>`,
    detalle: p => `<h2 class="th-card__title">${esc(p.id)} · paso ${esc(p.paso)}</h2><p class="muted">${esc(p.ciclo)} · ${esc(p.nombre)}</p>
      <div class="chips"><span class="th-status th-status--info">${esc(p.negocio)}</span><span class="th-status th-status--neutro">${esc(p.idn1)} ${esc(p.n1)}</span></div>
      ${campo('Rol', p.rol)}${campo('Acción a ejecutar', p.accion)}${campo('Datos de prueba', p.datos)}${campo('Resultado esperado', p.resultado)}${campo('Punto de control', p.control)}`
      + formulario('ejec', 'E2E-' + p.id, EST_EJEC, S.ejec['E2E-' + p.id], 'Guardar resultado', true, { ciclo: 'IT2', id: p.id, negocio: p.negocio, idn1: p.idn1 }),
  },
  uat: {
    filtros: f => [sel('ciclo', 'Ciclo', ['UAT1', 'UAT2', FUERA], f.ciclo), sel('negocio', 'Negocio', uniq(UAT.map(u => u.negocio)), f.negocio), selUC(f), sel('origen', 'Origen', uniq(UAT.map(u => u.origen)), f.origen),
      sel('estado', 'Estado', EST_EJEC, f.estado), buscar(f.q, 'ID, escenario, usuario clave…')],
    filas: f => UAT.filter(u => (!f.ciclo || u.ciclo === f.ciclo) && (!f.negocio || u.negocio === f.negocio) && deUC(f.uc, u.usuario) && (!f.origen || u.origen === f.origen)
      && (!f.estado || estEjec('UAT-' + u.id) === f.estado) && txt(f.q, u.id, u.ref, u.escenario, u.usuario)),
    item: k => UAT.find(u => u.id === k),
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
    <div class="chips">${c.anulado ? st('Anulado') : ''}${c.manual ? '<span class="th-status th-status--info">Agregado a mano</span>' : ''}${c.alcance && c.alcance !== 'En alcance' ? st(c.alcance) : ''}${st(c.prioridad)}<span class="th-status th-status--neutro">${esc(c.clase)}</span>${c.uat ? `<span class="th-status th-status--info">${esc(c.uat)}</span>` : ''}${c.ciclo ? `<span class="th-status th-status--info">${esc(c.ciclo)}${c.regr ? ' + regresión' : ''}</span>` : ''}${c.v0 ? '<span class="th-status th-status--ok">En script v0</span>' : ''}</div>
    ${campo('Acción / funcionalidad', c.accion)}${campo('Escenario', c.escenario)}${campo('Detalle del caso', c.detalle)}
    ${conPasos ? campo('Precondiciones', c.precond) + campo('Pasos', c.pasos) : ''}${campo('Resultado esperado', c.resultado)}
    ${c.sql ? `<h3>Sentencia SQL en ALG</h3><pre class="sql">${esc(c.sql)}</pre>` : ''}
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
  const dis = desh(col);
  return `<div class="form" data-col="${col}" data-key="${esc(key)}">
    <div class="th-field"><span class="th-label">Estado</span><div class="th-segmented" role="group" aria-label="Estado">${estados.map(e => `<button type="button" data-est="${esc(e)}" aria-pressed="${(r.estado || 'Pendiente') === e}">${esc(e)}</button>`).join('')}</div></div>
    ${ejec ? `<label class="th-field"><span class="th-label">Nº de comprobante o evidencia</span><input class="th-input" data-c="evidencia" value="${esc(r.evidencia)}"${dis}></label>
    <label class="th-field"><span class="th-label">Nº de defecto</span><input class="th-input" data-c="defecto" value="${esc(r.defecto)}"${dis}></label>` : ''}
    ${conforme ? `<label class="th-check"><input type="checkbox" data-c="conforme"${r.conforme ? ' checked' : ''}${dis}> Conforme el usuario clave</label>` : ''}
    <label class="th-field"><span class="th-label">Observaciones</span><textarea class="th-textarea" data-c="obs"${dis}>${esc(r.obs)}</textarea></label>
    <div class="acciones"><button class="th-btn th-btn--primario" data-act="guardar"${dis}>${esc(boton)}</button>
    ${ejec && ctx ? `<button class="th-btn th-btn--secundario" data-act="nuevo-def" data-ciclo="${esc(ctx.ciclo)}" data-caso="${esc(ctx.id)}" data-neg="${esc(ctx.negocio)}" data-n1="${esc(ctx.idn1)}"${dis}>Registrar defecto</button>` : ''}</div>
    <p class="meta">${conRegistro() ? esc(quien(S[col][key])) : 'Solo consulta: para registrar resultados entrá a la app con tu usuario.'}</p></div>`;
}
// Validación del caso: "No aplica" pide el motivo; "Modificar" deja proponer el cambio sobre los campos del caso.
const CAMPOS_PROP = [['accion', 'Acción / funcionalidad'], ['variables', 'Variables'], ['escenario', 'Escenario'], ['detalle', 'Detalle del caso'], ['resultado', 'Resultado esperado'], ['responsable', 'Responsable del caso']];
function propuestaHtml(r) {
  const cs = CAMPOS_PROP.filter(([k]) => r && r['p_' + k]);
  return cs.length ? `<div class="th-alert th-alert--info" style="margin-top:12px;display:block"><b>Cambio propuesto${r.por_nombre || S.names[r.por] ? ' por ' + esc(S.names[r.por] || r.por_nombre) : ''}</b>
    ${cs.map(([k, t]) => `<div style="margin-top:6px"><span class="muted">${esc(t)}:</span> ${esc(r['p_' + k])}</div>`).join('')}</div>` : '';
}
function formValidacion(c) {
  const r = S.val[c.id] || {}, dis = desh('val'), est = r.estado || 'Pendiente';
  const campoP = ([k, t]) => { const v = r['p_' + k] || c[k] || '', largo = ['escenario', 'detalle', 'resultado'].includes(k);
    return `<label class="th-field"><span class="th-label">${esc(t)}</span>${largo ? `<textarea class="th-textarea" data-c="p_${k}" data-orig="${esc(c[k])}"${dis}>${esc(v)}</textarea>` : `<input class="th-input" data-c="p_${k}" data-orig="${esc(c[k])}" value="${esc(v)}"${dis}>`}</label>`; };
  return `${est === 'Modificar' ? propuestaHtml(r) : ''}<div class="form" data-col="val" data-key="${esc(c.id)}">
    <div class="th-field"><span class="th-label">Validación del usuario clave</span><div class="th-segmented" role="group" aria-label="Estado">${EST_VAL.map(e => `<button type="button" data-est="${esc(e)}" aria-pressed="${est === e}">${esc(e)}</button>`).join('')}</div></div>
    <div class="propuesta${est === 'Modificar' ? '' : ' oculto'}" style="display:grid;gap:12px"><p class="muted" style="margin:0">Cambiá lo que haga falta: se guarda como propuesta y el caso original queda igual hasta que se apruebe.</p>${CAMPOS_PROP.map(campoP).join('')}</div>
    <label class="th-field"><span class="th-label" data-lbl-obs>${est === 'No aplica' ? 'Motivo por el que no aplica (obligatorio)' : est === 'Modificar' ? 'Por qué hay que modificarlo' : 'Observaciones'}</span><textarea class="th-textarea" data-c="obs"${dis}>${esc(r.obs)}</textarea></label>
    <div class="acciones"><button class="th-btn th-btn--primario" data-act="guardar"${dis}>Guardar validación</button></div>
    <p class="meta">${conRegistro() ? esc(quien(r.fecha ? r : null)) : 'Solo consulta: para registrar resultados entrá a la app con tu usuario.'}</p></div>`;
}
function accionesCU(c) {
  if (!c.manual) return '';
  const ed = puedeEditarCU(c) ? '' : ' disabled';
  return `<p class="meta">Cargado por ${esc(S.names[c.autor] || c.autor_nombre || 'un usuario')}${c.creado ? ', el ' + fdt(c.creado) : ''}</p>
    <div class="acciones" style="margin-top:12px"><button class="th-btn th-btn--secundario th-btn--sm" data-act="editar-cu" data-k="${esc(c.id)}"${ed || (c.anulado ? ' disabled' : '')}>Editar caso</button>
    <button class="th-btn th-btn--secundario th-btn--sm" data-act="anular-cu" data-k="${esc(c.id)}"${ed}>${c.anulado ? 'Restaurar caso' : 'Anular caso'}</button></div>
    ${ed && S.modo === 'api' ? '<p class="meta">Solo quien cargó el caso o un administrador lo pueden cambiar.</p>' : ''}`;
}
function formCaso(d) {
  const dis = desh('cun'), nuevo = !d.id;
  const s1 = (c, l, ops) => `<label class="th-field"><span class="th-label">${l}</span><select class="th-select" data-c="${c}"${dis}>${ops.map(([v, t]) => `<option value="${esc(v)}"${v === (d[c] || '') ? ' selected' : ''}>${esc(t)}</option>`).join('')}</select></label>`;
  const i1 = (c, l, ph, extra = '') => `<label class="th-field"><span class="th-label">${l}</span><input class="th-input" data-c="${c}" value="${esc(d[c])}" placeholder="${esc(ph || '')}"${extra}${dis}></label>`;
  const t1 = (c, l, ph) => `<label class="th-field"><span class="th-label">${l}</span><textarea class="th-textarea" data-c="${c}" placeholder="${esc(ph || '')}"${dis}>${esc(d[c])}</textarea></label>`;
  const procs = PROC.map(p => [String(p['id N1']), `${p['id N1']} · ${p['Nivel 1']} (${p.Negocio})`]);
  return `<h2 class="th-card__title">${nuevo ? 'Nuevo caso de uso' : 'Editar ' + esc(d.id)}</h2>
    <p class="muted">${nuevo ? 'El número se asigna al guardar (CU-proceso-M01, M02…). Los campos con * son obligatorios.' : 'Los cambios se ven enseguida en el catálogo y en las pruebas.'}</p>
    <div class="form" data-col="cun" data-key="${esc(d.id || '')}" style="border-top:0;margin-top:8px;padding-top:0">
    ${s1('idn1', 'Proceso Nivel 1 *', [['', 'Elegí el proceso…'], ...procs])}
    ${i1('accion', 'Acción / funcionalidad *', 'Ej.: Registrar factura de compra', ' list="dl-acciones"')}<datalist id="dl-acciones">${uniq(CU_BASE.filter(c => c.idn1 === d.idn1).map(c => c.accion)).map(a => `<option value="${esc(a)}">`).join('')}</datalist>
    ${i1('escenario', 'Escenario *', 'Qué caso puntual se prueba')}
    ${i1('variables', 'Variables', 'Ej.: Moneda = US$; Condición IVA = Monotributista')}
    ${t1('detalle', 'Detalle del caso *', 'Por qué hace falta, qué lo diferencia de los casos que ya están')}
    ${t1('precond', 'Precondiciones', 'Datos o configuración que tienen que existir antes')}
    ${t1('pasos', 'Pasos', '1) …\n2) …')}
    ${t1('resultado', 'Resultado esperado *', 'Qué tiene que pasar en el sistema')}
    ${i1('responsable', 'Responsable del caso *', 'Usuario clave', ' list="dl-uc"')}<datalist id="dl-uc">${UCLAVES.map(u => `<option value="${esc(u)}">`).join('')}</datalist>
    <div class="th-grid th-grid--2">${s1('prioridad', 'Prioridad', [['Alta', 'Alta'], ['Media', 'Media'], ['Baja', 'Baja']])}${s1('clase', 'Clase', [['Puntual', 'Puntual'], ['Combinatorio', 'Combinatorio'], ['Negativo / control', 'Negativo / control']])}
    ${s1('ciclo', 'Prueba integral (IT)', [['', 'No entra en IT'], ['IT1', 'IT1'], ['IT2', 'IT2'], ['IT3', 'IT3']])}${s1('uat', 'Prueba de usuarios (UAT)', [['', 'No entra en UAT'], ['UAT1', 'UAT1'], ['UAT2', 'UAT2']])}</div>
    <div class="acciones"><button class="th-btn th-btn--primario" data-act="guardar-cu"${dis}>${nuevo ? 'Agregar caso' : 'Guardar cambios'}</button><button class="th-btn th-btn--secundario" data-act="cancelar-cu">Cancelar</button></div>
    ${puede('cun') ? '' : '<p class="meta">Para agregar casos entrá a la app con tu usuario.</p>'}</div>`;
}
function formDefecto(d) {
  d = d || {};
  const dis = desh('def');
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

const notaAlcance = () => `<details class="th-card alcance mb"><summary><b>Qué contempla este catálogo y qué no</b> <span class="muted">· tocá para ver</span></summary>
  <p>Los casos salen de lo que se registra hoy en ALG (auditoría de transacciones 2024-2025), de los procesos del calendario y de lo que pidieron los usuarios clave en sus planillas (casos CU-…-UC-…).</p>
  <p><b>Sentencias SQL de ALG:</b> las consultas y correcciones a medida que hoy se ejecutan en ALG están como casos CU-…-SQL-… en su proceso (filtro Origen), con el texto de la sentencia y su historial en la auditoría.</p>
  <p><b>No están contemplados por defecto:</b> otras consultas y reportes armados a medida (fuera de ALG), salvo los que pidió algún usuario clave; cambios de parámetros del sistema más allá de la parametrización general; la liquidación de comisiones como proceso propio (solo figura como deducción en contratos y facturas); la modificación o anulación manual de asientos.</p>
  <p><b>Fuera de alcance por defecto:</b> el circuito de producción de Siembras Asociadas (queda visible, pero fuera del plan de pruebas hasta que se confirme). <b>A confirmar por el usuario:</b> las operaciones de estación de servicio (EESS) de Combustible.</p>
  <p>Si tu operación necesita algo que no está, agregalo con <b>Nuevo caso</b>. Si un caso no corresponde, marcalo <b>No aplica</b> con el motivo: lo que se aprueba acá es lo que se prueba después.</p></details>`;
function vistaLista(v) {
  const L = LISTAS[v], f = (S.f[v] ||= {});
  return `${S.soloConsulta ? avisoHtml() : ''}${v === 'catalogo' ? notaAlcance() : ''}<section class="th-card toolbar-card"><div class="th-toolbar">${L.filtros(f).join('')}
    <div class="th-toolbar__actions">${v === 'catalogo' ? `<button class="th-btn th-btn--primario" data-act="nuevo-cu"${desh('cun')}><svg class="th-icon"><use href="#i-mas"/></svg>Nuevo caso</button>` : ''}${v === 'defectos' ? `<button class="th-btn th-btn--primario" data-act="nuevo-def"${desh('def')}><svg class="th-icon"><use href="#i-mas"/></svg>Nuevo defecto</button>` : ''}<button class="th-btn th-btn--secundario" data-act="limpiar">Limpiar</button></div></div></section>
    <div class="th-split"><div id="lst"></div><aside class="th-card det" id="det" aria-live="polite"></aside></div>`;
}
const roFiltros = 'ResizeObserver' in window ? new ResizeObserver(() => medirFiltros()) : null;
function medirFiltros() {
  const tb = $('.toolbar-card'); if (!tb) return;
  document.documentElement.style.setProperty('--filtros-h', tb.offsetHeight + 'px');
  if (roFiltros && !tb.dataset.obs) { tb.dataset.obs = 1; roFiltros.observe(tb); }
}
function dibujarLista() {
  const v = S.vista, L = LISTAS[v]; if (!L) return;
  medirFiltros();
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
  if (v === 'catalogo' && S.editCU) { det.innerHTML = formCaso(S.editCU); return; }
  const k = S.sel[v];
  const r = k != null && (v === 'defectos' ? S.def[k] : L.item ? L.item(k) : L.filas({}).find(x => String(L.clave(x)) === String(k)));
  det.innerHTML = r ? L.detalle(r) : `<div class="th-empty"><strong>Elegí una fila</strong>El detalle y el registro aparecen acá.</div>`;
}
const avisoHtml = () => `<div class="th-alert th-alert--info mb" role="status"><svg class="th-icon"><use href="#i-info"/></svg>Modo consulta: esta copia no está conectada a la base compartida, así que se puede ver todo pero no registrar resultados.</div>`;

// ---------------------------------------------------------------- pantallas
// Lo que está fuera de alcance por defecto (Siembras Asociadas) se ve en las listas pero no cuenta en el avance.
const FUERA = 'Fuera de alcance', enPlan = r => r.ciclo !== FUERA;
function contar() {
  const ITp = IT.filter(enPlan), UATp = UAT.filter(enPlan);
  const ejecIT = ITp.filter(r => estEjec(r.key) !== 'Pendiente').length, okIT = ITp.filter(r => estEjec(r.key) === 'OK').length;
  const ejecU = UATp.filter(u => estEjec('UAT-' + u.id) !== 'Pendiente').length, okU = UATp.filter(u => estEjec('UAT-' + u.id) === 'OK').length;
  const val = CU.filter(c => estVal(c.id) === 'Validado').length, mod = CU.filter(c => estVal(c.id) === 'Modificar').length;
  const ab = Object.values(S.def).filter(d => !['Cerrado', 'Rechazado'].includes(d.estado));
  return { ejecIT, okIT, ejecU, okU, nIT: ITp.length, nU: UATp.length, val, mod, ab, crit: ab.filter(d => d.severidad === 'Crítica' || d.severidad === 'Alta').length };
}
function vInicio() {
  const c = contar(), P = PLAN, h = hoy();
  const hitos = P.tareas.filter(t => t.tipo === 'Hito' && dnum(t.fin) >= h).slice(0, 6);
  const negs = uniq(IT.filter(enPlan).map(r => r.negocio));
  const bars = negs.map(n => { const rs = IT.filter(r => enPlan(r) && r.negocio === n), e = rs.filter(r => estEjec(r.key) !== 'Pendiente').length, o = rs.filter(r => estEjec(r.key) === 'OK').length;
    return `<div class="bar"><span>${esc(n)}</span><span class="bar__track"><span class="bar__fill" style="width:${(e / rs.length * 100).toFixed(1)}%"></span><span class="bar__ok" style="width:${(o / rs.length * 100).toFixed(1)}%"></span></span><span class="bar__num">${nf.format(e)} / ${nf.format(rs.length)}</span></div>`; }).join('');
  return `${S.soloConsulta ? avisoHtml() : ''}<div class="th-kpis mb">
    <div class="th-kpi"><div class="th-kpi__label">Casos de uso validados</div><div class="th-kpi__value">${nf.format(c.val)} <small class="muted">de ${nf.format(CU.length)}</small></div><div class="th-kpi__trend">${nf.format(c.mod)} a modificar</div></div>
    <div class="th-kpi"><div class="th-kpi__label">Pruebas IT ejecutadas</div><div class="th-kpi__value">${pf(c.ejecIT / c.nIT)}</div><div class="th-kpi__trend${c.okIT ? ' is-up' : ''}">${nf.format(c.okIT)} OK de ${nf.format(c.nIT)}</div></div>
    <div class="th-kpi"><div class="th-kpi__label">Pruebas UAT ejecutadas</div><div class="th-kpi__value">${pf(c.ejecU / c.nU)}</div><div class="th-kpi__trend${c.okU ? ' is-up' : ''}">${nf.format(c.okU)} OK de ${nf.format(c.nU)}</div></div>
    <div class="th-kpi"><div class="th-kpi__label">Defectos abiertos</div><div class="th-kpi__value">${nf.format(c.ab.length)}</div><div class="th-kpi__trend${c.crit ? ' is-down' : ''}">${nf.format(c.crit)} críticos o altos</div></div></div>
    <div class="th-split"><div class="th-stack">
      <section class="th-card"><div class="th-card__header"><div><h2 class="th-card__title">Avance de pruebas IT por negocio</h2><p class="th-card__subtitle">Pruebas ejecutadas sobre el total del negocio (incluye regresión y ciclos E2E).</p></div></div>
        <div class="bars">${bars}</div><div class="legend"><span><i style="background:var(--verde-principal)"></i>OK</span><span><i style="background:var(--teal)"></i>Ejecutadas con otro resultado</span><span><i style="background:var(--superficie-tenue)"></i>Pendientes</span></div></section>
      <section class="th-card"><div class="th-card__header"><h2 class="th-card__title">Hallazgos del relevamiento de ALG</h2></div><ul class="list">${P.hallazgos.slice(0, 7).map(x => `<li><b>${esc(x[0])}</b><span>${esc(x[1])}</span></li>`).join('')}</ul></section>
    </div><aside class="th-stack">
      <div class="th-highlight"><div class="th-highlight__label">Salida en vivo objetivo</div><div class="th-highlight__value">${fd(P.objetivo)}</div>
        <div class="th-highlight__sub">${P.holgura_sem >= 0 ? `El plan llega el ${fd(P.salida_plan)}: ${sem(P.holgura_sem)} semanas de holgura` : `El plan llega el ${fd(P.salida_plan)}: ${sem(-P.holgura_sem)} semanas tarde`}</div></div>
      <section class="th-card"><div class="th-card__header"><h2 class="th-card__title">Próximos hitos</h2></div><ul class="list">${hitos.map(t => `<li><b>${fd(t.fin)}</b><span>${esc(t.nombre.replace(/^Hito H\d: /, ''))}</span></li>`).join('')}</ul></section>
      <section class="th-card"><div class="th-card__header"><h2 class="th-card__title">Ciclos de prueba</h2></div><ul class="list">${P.ciclos.map(x => `<li><b>${esc(x.id)}</b><span>${fd(x.ini)} al ${fd(x.fin)} · ${esc(x.nombre)}</span></li>`).join('')}</ul></section>
    </aside></div>`;
}
const ESTT = ['Pendiente', 'En curso', 'Terminada', 'Atrasada', 'Bloqueada'];
const selEst = (k, ops, def) => `<select data-est-k="${esc(k)}" aria-label="Estado"${desh('est')}>${ops.map(o => `<option${o === estGen(k, def) ? ' selected' : ''}>${esc(o)}</option>`).join('')}</select>`;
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
    <div class="th-kpi"><div class="th-kpi__label">Salida objetivo</div><div class="th-kpi__value">${fd(PLAN.objetivo)}</div><div class="th-kpi__trend ${PLAN.holgura_sem >= 0 ? 'is-up' : 'is-down'}">${PLAN.holgura_sem >= 0 ? sem(PLAN.holgura_sem) + ' semanas de holgura' : sem(-PLAN.holgura_sem) + ' semanas tarde'}</div></div>
    <div class="th-kpi"><div class="th-kpi__label">Tareas terminadas</div><div class="th-kpi__value">${nf.format(T.filter(t => t.tipo === 'Tarea' && estGen('tarea-' + t.id, '') === 'Terminada').length)} <small class="muted">de ${nf.format(T.filter(t => t.tipo === 'Tarea').length)}</small></div></div></div>
    <div class="th-table-wrap"><table class="th-table plain gantt"><thead><tr><th>ID</th><th>Fase / tarea</th><th>Responsable</th><th>Inicio</th><th>Fin</th><th>Estado</th><th class="tl">${meses.map(m => `<span class="m" style="left:${pc(m[0])}%">${esc(m[1])}</span>`).join('')}</th></tr></thead><tbody>${filas}</tbody></table></div>
    <p class="muted" style="margin-top:10px">${S.modo === 'api' ? (esAdmin() ? 'Para cambiar fechas, duraciones, predecesoras o responsables, andá a Administrar → Parámetros del plan.' : 'Las fechas y los estados de las tareas los actualizan los administradores (Sistemas).')
      : `Fechas de ejemplo (inicio ${fd(PLAN.inicio)}). Para cambiarlas, modificá Parámetros en la planilla del plan y volvé a exportar.`} Línea roja: hoy.</p>`;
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

// ---------------------------------------------------------------- administración (solo servidor propio, rol admin)
const ADMIN = new Set(['parametros', 'usuarios', 'sso']);
const inp = (attrs, v, cls) => `<input ${attrs} value="${esc(v ?? '')}"${cls ? ` class="${cls}"` : ''}>`;
function vParametros() {
  S.borr ||= JSON.parse(JSON.stringify({ tareas: {}, ...S.plancfg }));
  const d = S.borr, P2 = calcPlan(PLAN_BASE, d), B = PLAN_BASE;
  const cambio = (id, n, v) => String(v ?? '') !== String(BASE_IDX[id][n] ?? '') ? 'cambio' : '';
  const filas = P2.tareas.map(t => t.tipo === 'Fase'
    ? `<tr class="fase"><td class="id">${esc(t.id)}</td><td colspan="5">${esc(t.nombre)}</td><td class="num" id="pi-${sid(t.id)}">${fd(t.ini)}</td><td class="num" id="pf-${sid(t.id)}">${fd(t.fin)}</td></tr>`
    : `<tr><td class="id">${esc(t.id)}</td><td class="wrap">${esc(t.nombre)}</td>
      <td>${inp(`data-par="pred" data-id="${esc(t.id)}" aria-label="Predecesora de ${esc(t.id)}" size="4"`, t.pred, cambio(t.id, 'pred', t.pred))}</td>
      <td>${inp(`data-par="des" data-id="${esc(t.id)}" type="number" min="0" max="104" step="1" aria-label="Desfase de ${esc(t.id)} en semanas"`, t.des, cambio(t.id, 'des', t.des))}</td>
      <td>${t.tipo === 'Hito' ? '<span class="muted">hito</span>' : inp(`data-par="dur" data-id="${esc(t.id)}" type="number" min="1" max="104" step="1" aria-label="Duración de ${esc(t.id)} en semanas"`, t.dur, cambio(t.id, 'dur', t.dur))}</td>
      <td>${inp(`data-par="resp" data-id="${esc(t.id)}" aria-label="Responsable de ${esc(t.id)}"`, t.resp, 'ancho ' + cambio(t.id, 'resp', t.resp))}</td>
      <td class="num" id="pi-${sid(t.id)}">${fd(t.ini)}</td><td class="num" id="pf-${sid(t.id)}">${fd(t.fin)}</td></tr>`).join('');
  const nCambios = Object.keys(d.tareas || {}).length + (d.inicio ? 1 : 0) + (d.objetivo ? 1 : 0);
  return `<section class="th-card mb"><div class="th-card__header"><div><h2 class="th-card__title">Fechas del proyecto</h2>
      <p class="th-card__subtitle">Los cambios se ven al instante en esta pantalla y, al guardarlos, en el plan, los ciclos de prueba, el cutover y el inicio para todos los usuarios.</p></div></div>
    <div class="th-grid th-grid--4">
      <label class="th-field"><span class="th-label">Inicio del proyecto (lunes)</span><input class="th-input" type="date" data-par="inicio" value="${esc(P2.inicio)}"></label>
      <label class="th-field"><span class="th-label">Salida en vivo objetivo (D)</span><input class="th-input" type="date" data-par="objetivo" value="${esc(P2.objetivo)}"></label>
      <div class="th-kpi"><div class="th-kpi__label">Salida según el plan</div><div class="th-kpi__value" id="par-salida">${fd(P2.salida_plan)}</div></div>
      <div class="th-kpi"><div class="th-kpi__label">Holgura</div><div class="th-kpi__value" id="par-holgura">${sem(P2.holgura_sem)} sem.</div></div>
    </div>
    <div id="par-avisos">${avisosPlan(P2)}</div>
    <div class="th-toolbar__actions" style="margin-top:12px"><button class="th-btn th-btn--primario" data-act="par-guardar">Guardar cambios</button>
      <button class="th-btn th-btn--secundario" data-act="par-descartar">Descartar lo no guardado</button>
      <button class="th-btn th-btn--texto" data-act="par-original">Volver a los valores de la planilla</button>
      <span class="muted" id="par-n">${nCambios ? `${nf.format(nCambios)} valor(es) distintos de la planilla original` : 'Sin cambios respecto de la planilla original'}</span></div></section>
    <div class="th-table-wrap"><table class="th-table plain gantt params"><thead><tr><th>ID</th><th>Fase / tarea</th><th>Predecesora</th><th>Desfase (sem.)</th><th>Duración (sem.)</th><th>Responsable</th><th>Inicio</th><th>Fin</th></tr></thead><tbody>${filas}</tbody></table></div>
    <p class="muted" style="margin-top:10px">Inicio = fin de la predecesora + desfase; sin predecesora, inicio del proyecto + desfase. Las tareas empiezan lunes y terminan viernes. Los valores resaltados difieren de la planilla original (${esc(fd(B.inicio))}).</p>`;
}
const avisosPlan = P => P.avisos.length ? `<div class="th-alert th-alert--error" role="alert" style="margin-top:12px">${P.avisos.map(esc).join('<br>')}</div>`
  : (dnum(P.inicio) % 7 !== 4 ? '<div class="th-alert th-alert--aviso" style="margin-top:12px">La fecha de inicio tiene que ser un lunes.</div>' : '');
function editarParametro(el) {
  const d = S.borr, n = el.dataset.par, id = el.dataset.id, td = el.closest('td');
  if (!id) { if (!el.value) return; if (el.value === PLAN_BASE[n]) delete d[n]; else d[n] = el.value; }
  else {
    let v = el.value.trim();
    if (n === 'dur' || n === 'des') {
      const x = Number(v), ok = v !== '' && Number.isInteger(x) && x >= (n === 'dur' ? 1 : 0) && x <= 104;
      td.classList.toggle('err', !ok); if (!ok) return; v = x;
    }
    const t = (d.tareas[id] ||= {});
    if (String(v) === String(BASE_IDX[id][n] ?? '')) delete t[n]; else t[n] = v;
    if (!Object.keys(t).length) delete d.tareas[id];
    el.classList.toggle('cambio', n in t);
  }
  const P2 = calcPlan(PLAN_BASE, d);
  for (const t of P2.tareas) { const a = $('#pi-' + sid(t.id)), b = $('#pf-' + sid(t.id)); if (a) a.textContent = fd(t.ini); if (b) b.textContent = fd(t.fin); }
  $('#par-salida').textContent = fd(P2.salida_plan); $('#par-holgura').textContent = sem(P2.holgura_sem) + ' sem.';
  $('#par-avisos').innerHTML = avisosPlan(P2);
}
async function guardarParametros() {
  const P2 = calcPlan(PLAN_BASE, S.borr);
  if (P2.avisos.length) { toast('Corregí las predecesoras marcadas antes de guardar.', true); return; }
  if (main.querySelector('.params td.err')) { toast('Hay duraciones o desfases inválidos (números enteros de semanas).', true); return; }
  try {
    const ov = await api('plan-config', { method: 'PUT', body: S.borr });
    S.plancfg = ov; S.plancfgTxt = JSON.stringify(ov); PLAN = calcPlan(PLAN_BASE, ov); S.borr = null;
    toast('Plan actualizado para todos los usuarios'); refrescarVista(true);
  } catch (e) { toast(e.message, true); }
}

const fhora = s => s ? new Date(String(s).replace(' ', 'T') + (/Z|[+-]\d\d:?\d\d$/.test(s) ? '' : 'Z')).toLocaleString('es-AR', { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : '';
async function cargarUsuarios() {
  try { S.usuarios = await api('usuarios'); } catch (e) { S.usuarios = []; toast(e.message, true); }
  if (S.vista === 'usuarios') refrescarVista(true);
}
function vUsuarios() {
  if (!S.usuarios) { cargarUsuarios(); return '<div class="loading">Cargando usuarios…</div>'; }
  const U = S.usuarios, ad = U.filter(u => u.activo && u.rol === 'admin').length;
  const filas = U.map(u => `<tr${u.activo ? '' : ' style="opacity:.55"'}><td class="wrap"><b>${esc(u.nombre)}</b><div class="muted">${esc(u.email)} · ${esc({ automatica: 'alta automática', directorio: 'alta desde el directorio', manual: 'alta manual', consola: 'alta por consola' }[u.alta_origen] || '')}</div></td><td>${esc(u.departamento || '—')}</td>
    <td>${st(u.rol === 'admin' ? 'Administrador' : 'Usuario')}</td>
    <td><select class="th-select" data-u-rol="${u.id}" aria-label="Rol de ${esc(u.nombre)}" style="height:32px;min-width:170px">
      <option value="auto"${u.rol_manual ? '' : ' selected'}>Automático (por departamento)</option><option value="admin"${u.rol_manual && u.rol === 'admin' ? ' selected' : ''}>Fijo: administrador</option><option value="usuario"${u.rol_manual && u.rol === 'usuario' ? ' selected' : ''}>Fijo: usuario</option></select></td>
    <td><label class="th-check"><input type="checkbox" data-u-activo="${u.id}"${u.activo ? ' checked' : ''}> Activo</label></td>
    <td>${[u.vinculado_entra ? 'Microsoft' : '', u.tiene_password ? 'Contraseña' : ''].filter(Boolean).join(' · ') || '<span class="muted">Microsoft (al primer ingreso)</span>'}</td>
    <td class="num">${esc(fhora(u.ultimo_login_entra)) || '<span class="muted">—</span>'}</td></tr>`).join('');
  return `<div class="th-kpis mb"><div class="th-kpi"><div class="th-kpi__label">Usuarios activos</div><div class="th-kpi__value">${nf.format(U.filter(u => u.activo).length)}</div></div>
      <div class="th-kpi"><div class="th-kpi__label">Administradores</div><div class="th-kpi__value">${nf.format(ad)}</div></div></div>
    <div class="th-alert th-alert--info mb"><svg class="th-icon"><use href="#i-info"/></svg>Con rol automático, quien es del departamento configurado en Microsoft (SSO) entra como administrador y el resto de la organización como usuario; se recalcula en cada ingreso. Un rol fijo no cambia con el departamento.</div>
    <div class="th-split"><div class="th-table-wrap"><table class="th-table plain"><thead><tr><th>Persona</th><th>Departamento</th><th>Rol actual</th><th>Regla de rol</th><th>Estado</th><th>Ingresa con</th><th>Último ingreso con Microsoft</th></tr></thead><tbody>${filas}</tbody></table></div>
    <aside class="th-stack"><section class="th-card"><div class="th-card__header"><h2 class="th-card__title">Agregar desde Microsoft</h2></div>
      <label class="th-field"><span class="th-label">Buscar en el directorio</span><input class="th-input" data-dir placeholder="Nombre o correo (mínimo 2 letras)"></label>
      <div id="dir-res" class="th-stack" style="margin-top:10px"></div></section>
    <section class="th-card"><div class="th-card__header"><div><h2 class="th-card__title">Alta manual</h2><p class="th-card__subtitle">Para quien no está en el directorio o necesita contraseña.</p></div></div>
      <form id="alta-manual" class="th-stack">
        <label class="th-field"><span class="th-label">Correo</span><input class="th-input" name="email" type="email" required></label>
        <label class="th-field"><span class="th-label">Nombre</span><input class="th-input" name="nombre"></label>
        <label class="th-field"><span class="th-label">Rol</span><select class="th-select" name="rol"><option value="">Automático</option><option value="admin">Administrador</option><option value="usuario">Usuario</option></select></label>
        <label class="th-field"><span class="th-label">Contraseña (opcional, 10 caracteres o más)</span><input class="th-input" name="password" type="password" autocomplete="new-password"></label>
        <button class="th-btn th-btn--primario" type="submit">Agregar usuario</button></form></section></aside></div>`;
}
let dirTimer = null;
function buscarDirectorio(q) {
  clearTimeout(dirTimer);
  const box = $('#dir-res');
  if (q.trim().length < 2) { box.innerHTML = ''; return; }
  dirTimer = setTimeout(async () => {
    box.innerHTML = '<p class="muted">Buscando…</p>';
    try {
      const r = await api('admin/entra/directorio?buscar=' + encodeURIComponent(q.trim())); S.dirRes = r.resultados || [];
      box.innerHTML = S.dirRes.length ? S.dirRes.map((p, i) => `<div class="th-datarow" style="display:flex;justify-content:space-between;gap:8px;align-items:center"><span><b>${esc(p.nombre)}</b><br><span class="muted">${esc(p.email)} · ${esc(p.departamento || 'sin departamento')}</span></span>
        ${p.yaEnApp ? '<span class="th-status th-status--neutro">Ya está</span>' : `<button class="th-btn th-btn--secundario th-btn--sm" data-act="alta-dir" data-i="${i}">Agregar (${p.rolSugerido === 'admin' ? 'admin' : 'usuario'})</button>`}</div>`).join('')
        : '<p class="muted">No hay coincidencias.</p>';
    } catch (e) { box.innerHTML = `<div class="th-alert th-alert--error">${esc(e.message)}</div>`; }
  }, 400);
}
async function cambiarUsuario(id, body) {
  try { await api('usuarios/' + id, { method: 'PUT', body }); toast('Usuario actualizado'); }
  catch (e) { toast(e.message, true); }
  if (Number(id) === S.yo.id) { try { S.yo = await api('auth/yo'); } catch (e) { /* sesión vencida: ya se mostró el ingreso */ } }
  await cargarUsuarios();
}

async function cargarSso() {
  try { S.ssoCfg = await api('admin/entra-config'); } catch (e) { S.ssoCfg = { error: e.message }; }
  if (S.vista === 'sso') refrescarVista(true);
}
function vSso() {
  const c = S.ssoCfg;
  if (!c) { cargarSso(); return '<div class="loading">Cargando configuración…</div>'; }
  if (c.error) return `<div class="th-alert th-alert--error">${esc(c.error)}</div>`;
  const org = k => c.origen && c.origen[k] ? `<span class="muted"> · ${c.origen[k] === 'pantalla' ? 'cargado en esta pantalla' : 'tomado del archivo .env del servidor'}</span>` : '';
  const venc = c.dias_para_vencer == null ? '' : c.dias_para_vencer < 0 ? `<div class="th-alert th-alert--error mb">El secreto venció el ${fd(c.secret_vence)}. Nadie puede entrar con Microsoft hasta cargar uno nuevo.</div>`
    : c.dias_para_vencer <= 60 ? `<div class="th-alert th-alert--aviso mb">El secreto vence el ${fd(c.secret_vence)} (en ${nf.format(c.dias_para_vencer)} días). Pedile a Sistemas uno nuevo y cargalo acá.</div>` : '';
  return `${venc}<div class="th-split"><section class="th-card"><div class="th-card__header"><div><h2 class="th-card__title">Registro de la aplicación en Microsoft Entra ID</h2>
      <p class="th-card__subtitle">Lo que se guarda acá tiene prioridad sobre el archivo .env del servidor. Los cambios rigen desde el próximo ingreso.</p></div></div>
    <form id="form-sso" class="form-sso">
      <label class="th-check"><input type="checkbox" name="entra_activo"${c.activo ? ' checked' : ''}> Ingreso con Microsoft habilitado <span class="muted">(habilitalo recién cuando la URI de redirección esté registrada en Entra)</span></label>
      <label class="th-field"><span class="th-label">Id. de directorio (inquilino)${org('tenant_id')}</span><input class="th-input" name="tenant_id" value="${esc(c.tenant_id)}" spellcheck="false"></label>
      <label class="th-field"><span class="th-label">Id. de aplicación (cliente)${org('client_id')}</span><input class="th-input" name="client_id" value="${esc(c.client_id)}" spellcheck="false"></label>
      <label class="th-field"><span class="th-label">Secreto de cliente${org('secret')}</span><input class="th-input" name="client_secret" type="password" autocomplete="new-password" placeholder="${c.secret_configurado ? 'Guardado (' + esc(c.secret_masked) + '). Dejalo vacío para no cambiarlo.' : 'Sin cargar'}"></label>
      <div class="th-grid th-grid--2">
        <label class="th-field"><span class="th-label">Vencimiento del secreto</span><input class="th-input" name="secret_vence" type="date" value="${esc(c.secret_vence || '')}"></label>
        <label class="th-field"><span class="th-label">Dirección pública de la app${org('app_base_url')}</span><input class="th-input" name="app_base_url" value="${esc(c.app_base_url)}" placeholder="https://algcore.tomashnos.com.ar"></label></div>
      <label class="th-field"><span class="th-label">Departamentos de Microsoft que son administradores (separados por coma)</span><input class="th-input" name="admin_departamentos" value="${esc(c.admin_departamentos)}"></label>
      <label class="th-check"><input type="checkbox" name="alta_automatica"${c.alta_automatica ? ' checked' : ''}> Dar de alta automáticamente como usuario a cualquier persona de la organización que entre con Microsoft</label>
      <div class="th-toolbar__actions"><button class="th-btn th-btn--primario" type="submit">Guardar</button><button class="th-btn th-btn--secundario" type="button" data-act="sso-probar">Probar conexión con Microsoft</button></div>
      <div id="sso-prueba"></div></form></section>
    <aside class="th-stack"><section class="th-card"><div class="th-card__header"><h2 class="th-card__title">Estado</h2></div>
      <p>${c.configurado ? '<span class="th-status th-status--ok">Habilitado</span>' : !c.activo ? `<span class="th-status th-status--neutro">Desactivado</span> <span class="muted">${(c.faltan || []).length ? 'Además falta: ' + esc(c.faltan.join(', ')) : 'Los datos están completos; por ahora se entra solo con contraseña.'}</span>` : `<span class="th-status th-status--error">Incompleto</span> <span class="muted">Falta: ${esc((c.faltan || []).join(', '))}</span>`}</p>
      <h3 class="th-label" style="margin-top:14px">URI de redirección a registrar en Entra (plataforma Web)</h3>
      <code class="ruta">${esc(c.redirect_uri || 'Cargá la dirección pública de la app')}</code>
      <p class="muted" style="margin-top:10px">Permisos delegados: openid, profile, email y User.Read (para leer el departamento). Para buscar en el directorio desde Usuarios hace falta además el permiso de aplicación User.ReadBasic.All con consentimiento del administrador.</p></section></aside></div>`;
}
async function guardarSso(f) {
  const c = S.ssoCfg, body = {};
  for (const n of ['tenant_id', 'client_id', 'app_base_url', 'admin_departamentos']) if (f[n].value.trim() !== String(c[n] ?? '')) body[n] = f[n].value.trim();
  if (f.secret_vence.value !== (c.secret_vence || '')) body.secret_vence = f.secret_vence.value;
  if (f.client_secret.value.trim()) body.client_secret = f.client_secret.value.trim();
  if (f.alta_automatica.checked !== !!c.alta_automatica) body.alta_automatica = f.alta_automatica.checked;
  if (f.entra_activo.checked !== !!c.activo) body.entra_activo = f.entra_activo.checked;
  if (!Object.keys(body).length) { toast('No hay cambios para guardar.'); return; }
  try { S.ssoCfg = await api('admin/entra-config', { method: 'PUT', body }); toast('Configuración guardada'); refrescarVista(true); }
  catch (e) { toast(e.message, true); }
}

const VISTAS = {
  inicio: ['ALG CORE', 'Inicio', vInicio], catalogo: ['Casos de uso', 'Catálogo de casos de uso'], procesos: ['Casos de uso', 'Procesos N1'],
  'pruebas-it': ['Scripts de prueba', 'Pruebas IT'], e2e: ['Scripts de prueba', 'Ciclos E2E'], uat: ['Scripts de prueba', 'Pruebas UAT'],
  defectos: ['Scripts de prueba', 'Defectos'], datos: ['Scripts de prueba', 'Datos de prueba'],
  plan: ['Plan', 'Plan de trabajo', vPlan], implementacion: ['Plan', 'Implementación', vImplementacion], estrategia: ['Plan', 'Estrategia de pruebas', vEstrategia], riesgos: ['Plan', 'Riesgos', vRiesgos],
  parametros: ['Administrar', 'Parámetros del plan', vParametros], usuarios: ['Administrar', 'Usuarios', vUsuarios], sso: ['Administrar', 'Microsoft (SSO)', vSso],
};
function refrescarVista(completa) {
  if (!PLAN) return;
  let v = location.hash.slice(1);
  if (!VISTAS[v] || (ADMIN.has(v) && !esAdmin())) { if (v && ADMIN.has(v)) try { history.replaceState(null, '', '#inicio'); } catch (e) { /* sin historial */ } v = 'inicio'; }
  const cambio = v !== S.vista; S.vista = v;
  if (cambio && v === 'parametros') S.borr = null;
  if (cambio && v === 'usuarios') S.usuarios = null;
  if (cambio && v === 'sso') S.ssoCfg = null;
  const [g, t, fn] = VISTAS[v];
  $('#bc-grupo').textContent = g; $('#bc-pag').textContent = t; $('#titulo').textContent = t; document.title = `${t} · ALG CORE`;
  document.querySelectorAll('.th-nav .th-nav__link[href]').forEach(a => { const act = a.getAttribute('href') === '#' + v; if (act) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
  document.querySelectorAll('.th-nav__group > .th-nav__link').forEach(b => b.classList.toggle('is-parent-active', !!b.parentElement.querySelector('[aria-current="page"]')));
  if (ADMIN.has(v) && !cambio && !completa) return; // la sincronización periódica no pisa lo que el administrador está editando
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
  const pa = e.target.closest('[data-par]'); if (pa) { editarParametro(pa); return; }
  const dr = e.target.closest('[data-dir]'); if (dr) { buscarDirectorio(dr.value); return; }
  const el = e.target.closest('[data-f="q"]'); if (!el) return;
  (S.f[S.vista] ||= {}).q = el.value; S.pag[S.vista] = 0; dibujarLista();
});
main.addEventListener('change', async e => {
  const pn = e.target.closest('.form[data-col="cun"] select[data-c="idn1"]');
  if (pn) {
    const fm = pn.closest('.form'), resp = fm.querySelector('[data-c="responsable"]');
    if (!resp.value.trim() || Object.values(LIDER_N1).includes(resp.value.trim())) resp.value = LIDER_N1[pn.value] || '';
    $('#dl-acciones').innerHTML = uniq(CU_BASE.filter(c => c.idn1 === pn.value).map(c => c.accion)).map(a => `<option value="${esc(a)}">`).join('');
    return;
  }
  const f = e.target.closest('select[data-f]');
  if (f) { const ff = (S.f[S.vista] ||= {}); ff[f.dataset.f] = f.value; if (f.dataset.f === 'negocio') delete ff.idn1; S.pag[S.vista] = 0; main.innerHTML = vistaLista(S.vista); refrescarDetalle(true); dibujarLista(); return; }
  const es = e.target.closest('select[data-est-k]');
  if (es) { await guardar('est', es.dataset.estK, { estado: es.value }); return; }
  const ur = e.target.closest('select[data-u-rol]');
  if (ur) { await cambiarUsuario(ur.dataset.uRol, { rol: ur.value }); return; }
  const ua = e.target.closest('input[data-u-activo]');
  if (ua) { await cambiarUsuario(ua.dataset.uActivo, { activo: ua.checked }); }
});
main.addEventListener('submit', async e => {
  const f = e.target;
  if (f.id === 'form-sso') { e.preventDefault(); await guardarSso(f); }
  else if (f.id === 'alta-manual') {
    e.preventDefault();
    try {
      await api('usuarios', { method: 'POST', body: { email: f.email.value.trim(), nombre: f.nombre.value.trim(), rol: f.rol.value || undefined, password: f.password.value || undefined } });
      toast('Usuario agregado'); await cargarUsuarios();
    } catch (err) { toast(err.message, true); }
  }
});
function elegir(tr) {
  S.sel[S.vista] = tr.dataset.k; S.nuevoDef = null; S.editCU = null;
  document.querySelectorAll('#lst tr.sel').forEach(x => x.classList.remove('sel')); tr.classList.add('sel');
  refrescarDetalle(true);
  if (window.matchMedia('(max-width:1100px)').matches) $('#det').scrollIntoView({ behavior: 'smooth', block: 'start' });
}
main.addEventListener('keydown', e => { const tr = e.target.closest('#lst tbody tr'); if (tr && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); elegir(tr); } });
main.addEventListener('click', async e => {
  const tr = e.target.closest('#lst tbody tr'); if (tr) { elegir(tr); return; }
  const seg = e.target.closest('.th-segmented button[data-est]');
  if (seg) {
    seg.parentElement.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b === seg)));
    const fm = seg.closest('.form[data-col="val"]');
    if (fm) {
      const e = seg.dataset.est; fm.querySelector('.propuesta').classList.toggle('oculto', e !== 'Modificar');
      fm.querySelector('[data-lbl-obs]').textContent = e === 'No aplica' ? 'Motivo por el que no aplica (obligatorio)' : e === 'Modificar' ? 'Por qué hay que modificarlo' : 'Observaciones';
    }
    return;
  }
  const b = e.target.closest('[data-act]'); if (!b) return;
  const act = b.dataset.act;
  if (act === 'limpiar') { S.f[S.vista] = {}; S.pag[S.vista] = 0; main.innerHTML = vistaLista(S.vista); refrescarDetalle(true); dibujarLista(); }
  else if (act === 'pag') { S.pag[S.vista] = (S.pag[S.vista] || 0) + Number(b.dataset.d); dibujarLista(); $('#lst').scrollIntoView({ block: 'start' }); }
  else if (act === 'par-guardar') await guardarParametros();
  else if (act === 'par-descartar') { S.borr = null; refrescarVista(true); }
  else if (act === 'par-original') { S.borr = { tareas: {} }; refrescarVista(true); toast('Se cargaron los valores de la planilla. Tocá Guardar cambios para aplicarlos.'); }
  else if (act === 'alta-dir') {
    const p = S.dirRes[+b.dataset.i]; if (!p) return;
    b.disabled = true;
    try { await api('usuarios', { method: 'POST', body: { email: p.email, nombre: p.nombre, departamento: p.departamento, entra_oid: p.oid } }); toast(`${p.nombre} agregado`); await cargarUsuarios(); }
    catch (err) { toast(err.message, true); b.disabled = false; }
  }
  else if (act === 'sso-probar') {
    const box = $('#sso-prueba'); box.innerHTML = '<p class="muted">Probando…</p>';
    try { const r = await api('admin/entra-config/probar', { method: 'POST', body: {} }); box.innerHTML = `<div class="th-alert th-alert--${r.ok ? 'ok' : 'error'}">${esc(r.mensaje)}</div>`; }
    catch (err) { box.innerHTML = `<div class="th-alert th-alert--error">${esc(err.message)}</div>`; }
  }
  else if (act === 'ver-cu') { S.f.catalogo = { negocio: b.dataset.neg, idn1: b.dataset.n1 }; S.pag.catalogo = 0; location.hash = 'catalogo'; }
  else if (act === 'guardar') {
    const fm = b.closest('.form'), data = { estado: (fm.querySelector('[aria-pressed="true"]') || {}).dataset?.est || 'Pendiente' };
    fm.querySelectorAll('[data-c]').forEach(x => { data[x.dataset.c] = x.type === 'checkbox' ? x.checked : x.value.trim(); });
    if (fm.dataset.col === 'val') {
      // Solo se guarda como propuesta lo que cambió respecto del caso.
      fm.querySelectorAll('[data-c^="p_"]').forEach(x => { if (data.estado !== 'Modificar' || x.value.trim() === (x.dataset.orig || '').trim()) data[x.dataset.c] = ''; });
      if (data.estado === 'No aplica' && !data.obs) { toast('Escribí por qué el caso no aplica.', true); fm.querySelector('[data-c="obs"]').focus(); return; }
      if (data.estado === 'Modificar' && !data.obs && !CAMPOS_PROP.some(([k]) => data['p_' + k])) { toast('Cambiá algún campo del caso o explicá qué hay que modificar.', true); return; }
    }
    b.disabled = true; const ok = await guardar(fm.dataset.col, fm.dataset.key, data); b.disabled = false;
    if (ok) { dibujarLista(); refrescarDetalle(true); }
  }
  else if (act === 'nuevo-cu') {
    const idn1 = b.dataset.idn1 || ((S.f.catalogo || {}).idn1 || '').split(' ')[0] || '';
    S.editCU = { idn1, responsable: LIDER_N1[idn1] || '', prioridad: 'Media', clase: 'Puntual', ciclo: 'IT1', uat: '' };
    if (S.vista !== 'catalogo') location.hash = 'catalogo'; else { refrescarDetalle(true); $('#det').scrollIntoView({ block: 'nearest' }); }
  }
  else if (act === 'editar-cu') { const r = S.cun[b.dataset.k]; if (r) { S.editCU = { ...r, id: b.dataset.k }; refrescarDetalle(true); } }
  else if (act === 'cancelar-cu') { S.editCU = null; refrescarDetalle(true); }
  else if (act === 'anular-cu') {
    const r = S.cun[b.dataset.k]; if (!r) return;
    if (!r.anulado && !confirm(`¿Anular el caso ${b.dataset.k}? Deja de contar en el catálogo y en las pruebas; se puede restaurar desde Origen → Anulados.`)) return;
    const data = {}; for (const c of ['idn1', 'accion', 'variables', 'escenario', 'detalle', 'precond', 'pasos', 'resultado', 'responsable', 'prioridad', 'clase', 'ciclo', 'uat']) data[c] = r[c] ?? '';
    data.anulado = !r.anulado;
    b.disabled = true; const ok = await guardar('cun', b.dataset.k, data); b.disabled = false;
    if (ok) { dibujarLista(); refrescarDetalle(true); }
  }
  else if (act === 'guardar-cu') {
    const fm = b.closest('.form'), data = {};
    fm.querySelectorAll('[data-c]').forEach(x => { data[x.dataset.c] = x.value.trim(); });
    const falta = !data.idn1 ? 'el proceso Nivel 1' : !data.accion ? 'la acción o funcionalidad' : !data.escenario ? 'el escenario' : !data.detalle ? 'el detalle del caso'
      : !data.resultado ? 'el resultado esperado' : !data.responsable ? 'el responsable del caso' : '';
    if (falta) { toast(`Completá ${falta}.`, true); return; }
    let key = fm.dataset.key;
    if (key) data.anulado = !!(S.cun[key] && S.cun[key].anulado);
    else {
      const pre = `CU-${data.idn1}-M`, n = Math.max(0, ...Object.keys(S.cun).filter(k => k.startsWith(pre)).map(k => +k.slice(pre.length) || 0)) + 1;
      key = pre + String(n).padStart(2, '0'); data._nuevo = true; data.anulado = false;
    }
    b.disabled = true; const ok = await guardar('cun', key, data); b.disabled = false;
    if (ok) {
      S.editCU = null; S.sel.catalogo = ok; const fc = S.f.catalogo = { ...(S.f.catalogo || {}), origen: '' };
      let i = LISTAS.catalogo.filas(fc).findIndex(c => c.id === ok);
      if (i < 0) { S.f.catalogo = {}; i = LISTAS.catalogo.filas({}).findIndex(c => c.id === ok); } // los filtros lo dejaban afuera
      S.pag.catalogo = Math.max(0, Math.floor(i / PAG)); main.innerHTML = vistaLista('catalogo'); dibujarLista(); refrescarDetalle(true);
      $('#lst tr.sel')?.scrollIntoView({ block: 'center' });
    }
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
    if (!key) { const n = Math.max(0, ...Object.keys(S.def).map(k => +String(k).replace(/\D/g, '') || 0)) + 1; key = 'DEF-' + String(n).padStart(4, '0'); data._nuevo = true; }
    b.disabled = true; const ok = await guardar('def', key, data); b.disabled = false;
    if (ok) { S.nuevoDef = null; S.sel.defectos = ok; dibujarLista(); refrescarDetalle(true); }
  }
});
window.addEventListener('hashchange', () => refrescarVista(true));

iniciar()
  .catch(err => { main.innerHTML = `<div class="th-alert th-alert--error" role="alert">No se pudieron cargar los datos (${esc(err && err.message || err)}). Recargá la página.</div>`; });
}

/**
 * /api (todas con sesión): registros de la app, parámetros del plan, administración de usuarios
 * y de la configuración de Microsoft (§8 y §10 del estándar SSO THSA).
 */
import { Router } from 'express';
import bcrypt from 'bcryptjs';
import { getDb, getConfig, setConfig, auditar } from '../db.js';
import { requireAuth, requireAdmin } from '../middleware/auth.js';
import { cfg, configurado, activo, faltantes, REDIRECT_URI, buscarEnDirectorio, probarConfiguracion } from '../services/entraId.js';
import { departamentosAdmin, altaAutomatica, rolSugerido } from '../services/roles.js';

const router = Router();
router.use(requireAuth);

const txt = (v, max = 4000) => String(v ?? '').slice(0, max);
const GUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const FECHA = /^\d{4}-\d{2}-\d{2}$/;

// ── Registros: val (validación de casos), ejec (pruebas), def (defectos), est (estados del plan),
//    cun (casos de uso agregados a mano: los edita quien los cargó o un administrador) ──
const CAMPOS = {
  val: ['estado', 'obs', 'p_accion', 'p_variables', 'p_escenario', 'p_detalle', 'p_resultado', 'p_responsable'],
  cun: ['idn1', 'accion', 'variables', 'escenario', 'detalle', 'precond', 'pasos', 'resultado', 'responsable', 'prioridad', 'clase', 'ciclo', 'uat', 'anulado'],
  ejec: ['estado', 'evidencia', 'defecto', 'obs', 'conforme'],
  def: ['ciclo', 'severidad', 'caso', 'negocio', 'estado', 'asignado', 'descripcion', 'pasos'],
  est: ['estado'],
};
const SOLO_ADMIN = new Set(['est']); // estados de tareas, Go / No-Go, migración, cutover y riesgos
const OPC_CUN = { prioridad: ['Alta', 'Media', 'Baja'], clase: ['Combinatorio', 'Puntual', 'Negativo / control'], ciclo: ['', 'IT1', 'IT2', 'IT3'], uat: ['', 'UAT1', 'UAT2'] };

// Valida un caso de uso agregado a mano. Devuelve el mensaje de error o null.
function errorCasoNuevo(d) {
  if (!/^[A-Za-z0-9.]{1,8}$/.test(d.idn1 || '')) return 'Elegí el proceso Nivel 1 del caso.';
  for (const [c, n] of [['accion', 'la acción o funcionalidad'], ['escenario', 'el escenario'], ['detalle', 'el detalle del caso'], ['resultado', 'el resultado esperado'], ['responsable', 'el responsable del caso']]) {
    if (!String(d[c] || '').trim()) return `Completá ${n}.`;
  }
  for (const [c, ops] of Object.entries(OPC_CUN)) if (d[c] !== undefined && !ops.includes(d[c])) return `El valor de "${c}" no es válido.`;
  return null;
}
// Siguiente clave libre con el mismo prefijo (DEF-0007 → DEF-0008, CU-2.01-M01 → CU-2.01-M02).
function claveLibre(col, k) {
  const m = /^(.*?)(\d+)$/.exec(k); if (!m) return null;
  const existe = getDb().prepare('SELECT 1 FROM registros WHERE col = ? AND k = ?');
  for (let n = Number(m[2]) + 1; n < Number(m[2]) + 1000; n++) {
    const cand = m[1] + String(n).padStart(m[2].length, '0');
    if (!existe.get(col, cand)) return cand;
  }
  return null;
}

router.get('/registros', (req, res) => {
  const filas = getDb().prepare(`SELECT r.col, r.k, r.data, r.fecha, r.usuario_id, u.nombre, u.email
                                 FROM registros r LEFT JOIN usuarios u ON u.id = r.usuario_id`).all();
  const out = { val: {}, ejec: {}, def: {}, est: {}, cun: {} };
  for (const f of filas) {
    if (!out[f.col]) continue;
    let d = {};
    try { d = JSON.parse(f.data); } catch { /* fila dañada: se ignora */ }
    out[f.col][f.k] = { ...d, k: f.k, fecha: f.fecha, por: f.usuario_id, por_nombre: f.nombre || f.email || '' };
  }
  res.json(out);
});

router.put('/registros/:col/:k', (req, res) => {
  const { col } = req.params;
  let k = txt(req.params.k, 120);
  if (!CAMPOS[col] || !k) return res.status(400).json({ error: 'Registro inválido.' });
  if (SOLO_ADMIN.has(col) && req.user.rol !== 'admin') return res.status(403).json({ error: 'Solo los administradores cambian estados del plan.' });
  const data = {};
  for (const c of CAMPOS[col]) if (req.body?.[c] !== undefined) data[c] = typeof req.body[c] === 'boolean' ? req.body[c] : txt(req.body[c]);
  if (col === 'def' && !data.descripcion) return res.status(400).json({ error: 'El defecto necesita una descripción.' });
  if (col === 'val') {
    if (data.estado === 'No aplica' && !String(data.obs || '').trim()) return res.status(400).json({ error: 'Escribí por qué el caso no aplica.' });
    const prop = ['p_accion', 'p_variables', 'p_escenario', 'p_detalle', 'p_resultado', 'p_responsable'];
    if (data.estado === 'Modificar' && !String(data.obs || '').trim() && !prop.some(c => String(data[c] || '').trim())) {
      return res.status(400).json({ error: 'Cambiá algún campo del caso o explicá qué hay que modificar.' });
    }
    if (data.estado !== 'Modificar') for (const c of prop) delete data[c];
  }
  const fecha = Date.now();
  // Alta de un registro nuevo (defecto o caso): si otro usuario ya tomó esa clave, se usa la siguiente libre.
  const leer = (kk) => getDb().prepare('SELECT data FROM registros WHERE col = ? AND k = ?').get(col, kk);
  let previo = leer(k);
  if (req.body?._nuevo && previo) {
    k = claveLibre(col, k);
    if (!k) return res.status(409).json({ error: 'No se pudo asignar un número nuevo. Probá de nuevo.' });
    previo = null;
  }
  if (col === 'cun') {
    if (!/^CU-[A-Za-z0-9.]{1,8}-M\d{2,4}$/.test(k)) return res.status(400).json({ error: 'El ID del caso no es válido.' });
    if (typeof data.anulado !== 'boolean') data.anulado = data.anulado === 'true';
    const err = errorCasoNuevo(data);
    if (err) return res.status(400).json({ error: err });
    let ant = {};
    try { ant = previo ? JSON.parse(previo.data) : {}; } catch { ant = {}; }
    if (previo && req.user.rol !== 'admin' && ant.autor !== req.user.id) {
      return res.status(403).json({ error: 'Solo quien cargó el caso o un administrador lo pueden cambiar.' });
    }
    data.autor = previo ? ant.autor : req.user.id;
    data.autor_nombre = previo ? ant.autor_nombre : (req.user.nombre || req.user.email);
    data.creado = previo ? ant.creado : fecha;
  }
  getDb().prepare(`INSERT INTO registros (col, k, data, usuario_id, fecha) VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(col, k) DO UPDATE SET data = excluded.data, usuario_id = excluded.usuario_id, fecha = excluded.fecha`)
    .run(col, k, JSON.stringify(data), req.user.id, fecha);
  auditar(req.user.email, `registro:${col}`, { k, ...data });
  res.json({ ...data, k, fecha, por: req.user.id, por_nombre: req.user.nombre || req.user.email });
});

// ── Parámetros del plan (fechas, duraciones, predecesoras, responsables) ─────────────────
router.get('/plan-config', (req, res) => {
  let ov = {};
  try { ov = JSON.parse(getConfig('plan_overrides') || '{}'); } catch { ov = {}; }
  res.json(ov);
});

router.put('/plan-config', requireAdmin, (req, res) => {
  const b = req.body || {};
  const ov = {};
  for (const f of ['inicio', 'objetivo']) {
    if (b[f] === undefined || b[f] === '') continue;
    if (!FECHA.test(String(b[f]))) return res.status(400).json({ error: `La fecha "${f}" no es válida.` });
    ov[f] = String(b[f]);
  }
  if (ov.inicio && new Date(ov.inicio + 'T12:00:00Z').getUTCDay() !== 1) return res.status(400).json({ error: 'La fecha de inicio tiene que ser un lunes.' });
  ov.tareas = {};
  for (const [id, t] of Object.entries(b.tareas || {})) {
    const idL = txt(id, 8);
    const o = {};
    for (const n of ['dur', 'des']) {
      if (t?.[n] === undefined || t[n] === '') continue;
      const v = Number(t[n]);
      if (!Number.isInteger(v) || v < 0 || v > 104) return res.status(400).json({ error: `En ${idL}, "${n}" tiene que ser un número entero de semanas entre 0 y 104.` });
      o[n] = v;
    }
    if (t?.pred !== undefined) o.pred = txt(t.pred, 8).trim();
    if (t?.resp !== undefined) o.resp = txt(t.resp, 120).trim();
    if (Object.keys(o).length) ov.tareas[idL] = o;
  }
  setConfig('plan_overrides', JSON.stringify(ov), 'Ajustes del plan hechos por administradores');
  auditar(req.user.email, 'plan', ov);
  res.json(ov);
});

// ── Configuración de Microsoft (SSO) y reglas de rol ─────────────────────────────────────
const enmascarar = (s) => (s ? `••••••••${String(s).slice(-4)}` : '');
function estadoSso() {
  const c = cfg();
  const enBase = (k) => !!getConfig(k);
  const origen = (k, env) => (enBase(k) ? 'pantalla' : (process.env[env] ? 'entorno' : null));
  const vence = getConfig('entra_secret_vence') || (process.env.ENTRA_SECRET_VENCE || '').trim() || null;
  const hoy = new Date(new Date().toISOString().slice(0, 10) + 'T00:00:00Z');
  return {
    tenant_id: c.tenant, client_id: c.clientId, app_base_url: c.baseUrl,
    secret_configurado: !!c.clientSecret, secret_masked: enmascarar(c.clientSecret),
    origen: {
      tenant_id: origen('entra_tenant_id', 'ENTRA_TENANT_ID'), client_id: origen('entra_client_id', 'ENTRA_CLIENT_ID'),
      secret: origen('entra_client_secret', 'ENTRA_CLIENT_SECRET'), app_base_url: origen('app_base_url', 'APP_BASE_URL'),
    },
    secret_vence: vence,
    dias_para_vencer: vence ? Math.round((new Date(vence + 'T00:00:00Z') - hoy) / 86400000) : null,
    activo: activo(), configurado: configurado(), faltan: faltantes(), redirect_uri: c.baseUrl ? REDIRECT_URI() : null,
    admin_departamentos: departamentosAdmin().join(', '), alta_automatica: altaAutomatica(),
  };
}

router.get('/admin/entra-config', requireAdmin, (req, res) => res.json(estadoSso()));

router.put('/admin/entra-config', requireAdmin, (req, res) => {
  const { tenant_id, client_id, client_secret, app_base_url, secret_vence, admin_departamentos, alta_automatica, entra_activo } = req.body || {};
  const s = (v) => String(v ?? '').trim();
  if (tenant_id !== undefined && s(tenant_id) && !GUID.test(s(tenant_id))) return res.status(400).json({ error: 'El Id. de inquilino tiene que ser un GUID.' });
  if (client_id !== undefined && s(client_id) && !GUID.test(s(client_id))) return res.status(400).json({ error: 'El Id. de aplicación tiene que ser un GUID.' });
  if (app_base_url !== undefined && s(app_base_url)) {
    let u = null;
    try { u = new URL(s(app_base_url)); } catch { u = null; }
    if (!u) return res.status(400).json({ error: 'La dirección pública no es una URL válida.' });
    if (u.protocol !== 'https:' && u.hostname !== 'localhost') return res.status(400).json({ error: 'La dirección pública tiene que ser https (Microsoft no acepta http salvo en localhost).' });
  }
  if (secret_vence !== undefined && s(secret_vence) && !FECHA.test(s(secret_vence))) return res.status(400).json({ error: 'La fecha de vencimiento no es válida.' });
  if (admin_departamentos !== undefined && !s(admin_departamentos)) return res.status(400).json({ error: 'Indicá al menos un departamento administrador.' });

  if (tenant_id !== undefined) setConfig('entra_tenant_id', s(tenant_id), 'Id. de inquilino de Entra ID');
  if (client_id !== undefined) setConfig('entra_client_id', s(client_id), 'Id. de aplicación de Entra ID');
  if (app_base_url !== undefined) setConfig('app_base_url', s(app_base_url).replace(/\/+$/, ''), 'Dirección pública de la app');
  if (secret_vence !== undefined) setConfig('entra_secret_vence', s(secret_vence), 'Vencimiento del secreto de Entra ID');
  if (client_secret !== undefined) setConfig('entra_client_secret', s(client_secret), 'Secreto de cliente de Entra ID (secreto)');
  if (admin_departamentos !== undefined) setConfig('admin_departamentos', s(admin_departamentos), 'Departamentos de Entra que son administradores');
  if (entra_activo !== undefined) setConfig('entra_activo', entra_activo ? '1' : '0', 'Ingreso con Microsoft habilitado');
  if (alta_automatica !== undefined) setConfig('alta_automatica', alta_automatica ? '1' : '0', 'Alta automática como usuario al entrar con Microsoft');
  auditar(req.user.email, 'config_sso', {
    tenant_id, client_id, app_base_url, secret_vence, admin_departamentos, alta_automatica, entra_activo,
    secreto: client_secret === undefined ? 'sin cambios' : (s(client_secret) ? 'cambiado' : 'borrado'),
  });
  res.json(estadoSso());
});

router.post('/admin/entra-config/probar', requireAdmin, async (req, res) => res.json(await probarConfiguracion()));

router.get('/admin/entra/directorio', requireAdmin, async (req, res) => {
  if (!configurado()) return res.status(503).json({ error: 'El ingreso con Microsoft no está configurado.', faltan: faltantes() });
  const buscar = String(req.query.buscar || '').trim();
  if (buscar.length < 2) return res.json({ resultados: [] });
  try {
    const db = getDb();
    const porEmail = db.prepare('SELECT id, activo FROM usuarios WHERE email = ?');
    const porOid = db.prepare('SELECT id, activo FROM usuarios WHERE entra_oid = ?');
    const resultados = (await buscarEnDirectorio(buscar)).map((p) => {
      const ya = porOid.get(p.oid) || porEmail.get(p.email) || null;
      return { ...p, yaEnApp: !!ya, usuarioId: ya?.id || null, rolSugerido: rolSugerido(p.departamento, p.email) };
    });
    res.json({ resultados });
  } catch (e) {
    if (e.tipo === 'permiso') {
      return res.status(403).json({
        error: 'Microsoft no autoriza a esta aplicación a leer el directorio. Hay que agregarle el permiso de APLICACIÓN '
          + '"User.ReadBasic.All" (Microsoft Graph) con consentimiento del administrador, en Entra → Registros de aplicaciones → Permisos de API.',
      });
    }
    console.error('[ENTRA] Búsqueda en el directorio falló:', e.message);
    res.status(502).json({ error: 'No se pudo consultar el directorio de Microsoft. El detalle quedó en el log del servidor.' });
  }
});

// ── ABM de usuarios (§10) ───────────────────────────────────────────────────────────────
router.get('/usuarios', requireAdmin, (req, res) => {
  const filas = getDb().prepare(`SELECT id, email, nombre, rol, rol_manual, departamento, activo, alta_origen, creado,
      ultimo_login_entra, entra_oid IS NOT NULL AS vinculado_entra, password_hash IS NOT NULL AS tiene_password
      FROM usuarios ORDER BY activo DESC, rol, nombre`).all();
  res.json(filas.map((u) => ({ ...u, vinculado_entra: !!u.vinculado_entra, tiene_password: !!u.tiene_password, activo: !!u.activo, rol_manual: !!u.rol_manual })));
});

router.post('/usuarios', requireAdmin, (req, res) => {
  const b = req.body || {};
  const email = String(b.email || '').trim().toLowerCase();
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return res.status(400).json({ error: 'El correo no es válido.' });
  const rol = b.rol === 'admin' ? 'admin' : b.rol === 'usuario' ? 'usuario' : null;
  const password = String(b.password || '');
  if (!password && !configurado()) return res.status(400).json({ error: 'Sin el ingreso con Microsoft configurado, el usuario necesita contraseña.' });
  if (password && password.length < 10) return res.status(400).json({ error: 'La contraseña tiene que tener al menos 10 caracteres.' });
  const db = getDb();
  if (b.entra_oid && db.prepare('SELECT 1 FROM usuarios WHERE entra_oid = ?').get(String(b.entra_oid))) {
    return res.status(409).json({ error: 'Esa cuenta de Microsoft ya está vinculada a otro usuario.' });
  }
  if (db.prepare('SELECT 1 FROM usuarios WHERE email = ?').get(email)) return res.status(409).json({ error: 'Ya existe un usuario con ese correo.' });
  const rolFinal = rol || rolSugerido(b.departamento, email);
  const r = db.prepare(`INSERT INTO usuarios (email, nombre, rol, rol_manual, departamento, password_hash, entra_oid, alta_origen)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)`)
    .run(email, txt(b.nombre, 120) || email, rolFinal, rol ? 1 : 0, txt(b.departamento, 120) || null,
      password ? bcrypt.hashSync(password, 10) : null, b.entra_oid ? String(b.entra_oid) : null, b.entra_oid ? 'directorio' : 'manual');
  auditar(req.user.email, 'alta_usuario', { email, rol: rolFinal, origen: b.entra_oid ? 'directorio' : 'manual' });
  res.status(201).json({ id: r.lastInsertRowid });
});

router.put('/usuarios/:id', requireAdmin, (req, res) => {
  const db = getDb();
  const id = Number(req.params.id);
  const u = db.prepare('SELECT * FROM usuarios WHERE id = ?').get(id);
  if (!u) return res.status(404).json({ error: 'No existe ese usuario.' });
  const b = req.body || {};
  const cambios = {};
  if (b.nombre !== undefined) cambios.nombre = txt(b.nombre, 120);
  if (b.email !== undefined) {
    const e = String(b.email).trim().toLowerCase();
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(e)) return res.status(400).json({ error: 'El correo no es válido.' });
    if (db.prepare('SELECT 1 FROM usuarios WHERE email = ? AND id <> ?').get(e, id)) return res.status(409).json({ error: 'Ya existe otro usuario con ese correo.' });
    cambios.email = e;
  }
  if (b.rol !== undefined) {
    if (b.rol === 'auto') { cambios.rol_manual = 0; cambios.rol = rolSugerido(u.departamento, u.email); }
    else if (b.rol === 'admin' || b.rol === 'usuario') { cambios.rol_manual = 1; cambios.rol = b.rol; }
    else return res.status(400).json({ error: 'Rol inválido.' });
  }
  if (b.activo !== undefined) cambios.activo = b.activo ? 1 : 0;
  if (id === req.user.id && (cambios.activo === 0 || (cambios.rol && cambios.rol !== 'admin'))) {
    return res.status(400).json({ error: 'No podés quitarte el rol de administrador ni desactivarte a vos mismo.' });
  }
  if (b.password !== undefined && b.password !== '') {
    if (String(b.password).length < 10) return res.status(400).json({ error: 'La contraseña tiene que tener al menos 10 caracteres.' });
    cambios.password_hash = bcrypt.hashSync(String(b.password), 10);
  }
  if (b.quitar_password) {
    if (!u.entra_oid && !configurado()) return res.status(400).json({ error: 'Sin contraseña ni Microsoft, el usuario no podría entrar.' });
    cambios.password_hash = null;
  }
  const claves = Object.keys(cambios);
  if (claves.length) {
    db.prepare(`UPDATE usuarios SET ${claves.map((c) => `${c} = ?`).join(', ')} WHERE id = ?`).run(...claves.map((c) => cambios[c]), id);
    const vis = { ...cambios };
    if ('password_hash' in vis) vis.password_hash = vis.password_hash ? 'cambiada' : 'quitada';
    auditar(req.user.email, 'modif_usuario', { id, email: u.email, ...vis });
  }
  res.json({ ok: true });
});

export default router;

/**
 * Autorización propia de ALG CORE (el estándar deja el catálogo de roles a cada app).
 *
 *  - admin   : personas del departamento de Sistemas (configurable) o listadas en ADMIN_EMAILS.
 *              Cambian fechas y datos del plan, usuarios y la configuración de Microsoft.
 *  - usuario : el resto de la organización. Validan casos, registran pruebas y defectos.
 *
 * Por pedido del negocio, mientras "alta_automatica" esté en 1 cualquier persona de la organización
 * que entra con Microsoft queda dada de alta como usuario (el estándar no lo hace por defecto).
 * Un administrador puede apagarlo desde Administrar → Microsoft (SSO).
 */
import { getConfig } from '../db.js';

const norm = (s) => String(s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').trim().toLowerCase();

export function departamentosAdmin() {
  const v = getConfig('admin_departamentos') || process.env.ADMIN_DEPARTAMENTOS || 'Sistemas';
  return v.split(',').map((x) => x.trim()).filter(Boolean);
}

export function altaAutomatica() {
  const v = getConfig('alta_automatica') || (process.env.ALTA_AUTOMATICA || '1').trim();
  return v === '1';
}

export function rolSugerido(departamento, email) {
  const admins = (process.env.ADMIN_EMAILS || '').split(',').map(norm).filter(Boolean);
  if (admins.includes(norm(email))) return 'admin';
  const d = norm(departamento);
  if (!d) return 'usuario';
  return departamentosAdmin().map(norm).some((x) => d === x || d.includes(x)) ? 'admin' : 'usuario';
}

/**
 * Servidor de la app ALG CORE (Tomás Hnos.).
 * Sirve ../app, protege los datos con sesión y expone la API (ver README.md).
 */
import 'dotenv/config';
import './log.js';
import express from 'express';
import helmet from 'helmet';
import path from 'path';
import { fileURLToPath } from 'url';
import { getDb } from './db.js';
import { requireAuth } from './middleware/auth.js';
import authRoutes from './routes/auth.js';
import apiRoutes from './routes/api.js';
import { cfg, configurado } from './services/entraId.js';

const AQUI = path.dirname(fileURLToPath(import.meta.url));
const APP_DIR = process.env.APP_DIR || path.join(AQUI, '..', 'app');
const PORT = Number(process.env.PORT || 3000);

getDb();
// Con dirección pública https (detrás de IIS) se fuerza https en el navegador. Servida por http (por ejemplo
// http://servidor:3000 en una prueba) no: si no, el navegador pide los estilos y scripts por https y la página se rompe.
const esHttps = cfg().baseUrl.startsWith('https://');
const app = express();
app.set('trust proxy', 1); // detrás de IIS/ARR o Railway
app.use(helmet({
  strictTransportSecurity: esHttps,
  contentSecurityPolicy: {
    directives: {
      upgradeInsecureRequests: esHttps ? [] : null,
      defaultSrc: ["'self'"],
      scriptSrc: ["'self'"],
      styleSrc: ["'self'", "'unsafe-inline'", 'https://fonts.googleapis.com'],
      fontSrc: ["'self'", 'https://fonts.gstatic.com', 'data:'],
      imgSrc: ["'self'", 'data:'],
      connectSrc: ["'self'"],
      frameAncestors: ["'none'"],
      formAction: ["'self'"],
    },
  },
}));
app.use(express.json({ limit: '200kb' }));

app.get('/api/salud', (req, res) => res.json({ ok: true, sso: configurado() }));
app.use('/api/auth', authRoutes);
app.use('/api', apiRoutes);
app.use('/api', (req, res) => res.status(404).json({ error: 'No existe ese recurso.' }));

// Los datos de casos, pruebas y plan son internos: solo con sesión.
app.use('/data', requireAuth, express.static(path.join(APP_DIR, 'data'), { maxAge: 0 }));
app.get('/login', (req, res) => res.sendFile(path.join(APP_DIR, 'index.html')));
app.use(express.static(APP_DIR, { index: 'index.html' }));

app.use((err, req, res, next) => {
  console.error('[ERROR]', err.message);
  res.status(500).json({ error: 'Ocurrió un error en el servidor. El detalle quedó en el log.' });
});

app.listen(PORT, () => console.log(`ALG CORE escuchando en el puerto ${PORT} · SSO ${configurado() ? 'configurado' : 'sin configurar'}`));

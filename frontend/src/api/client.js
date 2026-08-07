import axios from 'axios';

const SESSION_KEY = 'mfec_auth_session';

const client = axios.create({ baseURL: '' });

client.interceptors.request.use(config => {
  try {
    const raw = sessionStorage.getItem(SESSION_KEY);
    if (raw) {
      const session = JSON.parse(raw);
      if (session && session.token) {
        config.headers.Authorization = `Bearer ${session.token}`;
      }
    }
  } catch {}
  return config;
});

// A 401 means the token is missing/expired/invalid — clear the stale session
// and let the app fall back to the login screen instead of silently leaving
// every page showing empty data with no explanation.
client.interceptors.response.use(
  res => res,
  err => {
    if (err.response && err.response.status === 401 && sessionStorage.getItem(SESSION_KEY)) {
      sessionStorage.removeItem(SESSION_KEY);
      sessionStorage.setItem('mfec_session_expired_flag', '1');
      window.dispatchEvent(new Event('mfec:session-expired'));
    }
    return Promise.reject(err);
  }
);

export default client;

// What the app remembers while someone signs in at an SSO provider.
const STATE = 'oidc_state';
const RETURN_TO = 'oidc_return_to';

/** The page inside the app to open after signing in. */
export function returnPath(redirect) {
  // "//example.com" would be another site.
  return typeof redirect === 'string' && /^\/(?![/\\])/.test(redirect) ? redirect : '/';
}

/** Start a login: the value to send to the provider, which it sends back. */
export function rememberSsoLogin(redirect) {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  const state = Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('');
  sessionStorage.setItem(STATE, state);
  sessionStorage.setItem(RETURN_TO, returnPath(redirect));
  return state;
}

/** The page to open, or null if this browser tab did not start the login. */
export function finishSsoLogin(state) {
  const saved = sessionStorage.getItem(STATE);
  const path = returnPath(sessionStorage.getItem(RETURN_TO));
  sessionStorage.removeItem(STATE);
  sessionStorage.removeItem(RETURN_TO);
  return saved && state === saved ? path : null;
}

/** Whether a failed request means that a signed-in user has been logged out. */
export function isExpiredLogin(error, wasSignedIn) {
  // The login page handles a wrong password itself.
  const isLogin = (error?.config?.url || '').startsWith('/auth/login');
  return wasSignedIn && error?.response?.status === 401 && !isLogin;
}

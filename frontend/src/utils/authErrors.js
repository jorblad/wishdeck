// The API answers in English; map the errors a family member can run into to
// translated texts.
const MESSAGES = {
  'Invalid credentials': 'login.errors.invalidCredentials',
  'Too many failed logins': 'login.errors.tooManyAttempts',
  'Account disabled': 'login.errors.accountDisabled',
  'Registration disabled': 'login.errors.registrationDisabled',
  'Email already registered': 'login.errors.emailTaken',
  'Username already in use': 'login.errors.usernameTaken',
  'Invalid email': 'login.errors.invalidEmail',
  'Invalid or expired reset link': 'login.errors.resetLinkInvalid',
  'Current password is incorrect': 'login.errors.currentPasswordWrong',
};

export function authErrorMessage(error, t) {
  const detail = error?.response?.data?.detail;
  if (typeof detail === 'string') {
    if (MESSAGES[detail]) return t(MESSAGES[detail]);
    if (detail.startsWith('Password must be')) return t('login.passwordHint');
  }
  return t(error?.response ? 'common.error' : 'login.errors.unreachable');
}

import { knownAuthError } from 'src/utils/authErrors';

// The API answers in English; map its errors to translated texts.
const MESSAGES = {
  'A valid http(s) URL is required.': 'error.invalidLink',
  'Already shared with this user': 'error.alreadyShared',
  'Cannot share with the owner': 'error.shareWithOwner',
  'Email already in use': 'login.errors.emailTaken',
  Forbidden: 'error.notAllowed',
  'Admin only': 'error.notAllowed',
  'Not found': 'error.gone',
  'User not found': 'error.gone',
  'Share not found': 'error.gone',
  'Group not found': 'error.gone',
  'Person not found': 'error.gone',
  'Member not found': 'error.gone',
  'You cannot deactivate your own account': 'error.ownAccount',
  'You cannot delete your own account': 'error.ownAccount',
  'You cannot remove your own admin role': 'error.ownAccount',
  'This user is already linked to another person': 'giftExchange.errors.userTaken',
  'Remove the person from their groups first': 'giftExchange.errors.inGroup',
  'You cannot change this person': 'giftExchange.errors.notAllowed',
  'You cannot link a wishlist to this person': 'giftExchange.errors.notAllowed',
  'Only whoever added the person can change the linked user': 'giftExchange.errors.notAllowed',
};

/**
 * What to tell people about a failed request, in their own language.
 * `fallback` is the text for errors that have none of their own.
 */
export function errorMessage(error, t, fallback = 'common.error') {
  if (error?.userMessage) return error.userMessage;
  if (error?.isAxiosError && !error.response) return t('login.errors.unreachable');
  const detail = error?.response?.data?.detail;
  if (typeof detail === 'string') {
    if (MESSAGES[detail]) return t(MESSAGES[detail]);
    if (detail.startsWith('Password must be')) return t('login.passwordHint');
  }
  return knownAuthError(error, t) || t(fallback);
}

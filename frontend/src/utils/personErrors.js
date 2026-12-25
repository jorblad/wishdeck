// The API answers in English; map its errors about people to translated texts.
const MESSAGES = {
  'This user is already linked to another person': 'giftExchange.errors.userTaken',
  'Remove the person from their groups first': 'giftExchange.errors.inGroup',
  'You cannot change this person': 'giftExchange.errors.notAllowed',
  'You cannot link a wishlist to this person': 'giftExchange.errors.notAllowed',
  'Only whoever added the person can change the linked user': 'giftExchange.errors.notAllowed',
};

export function personErrorMessage(error, t) {
  return t(MESSAGES[error?.response?.data?.detail] || 'common.error');
}

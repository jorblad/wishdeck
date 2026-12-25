// Visitors without an account get a token when they reserve an item. It is kept
// in this browser so they can release the item or mark it as bought later.
const STORAGE_KEY = 'wishdeck.claimTokens';

function readAll() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY)) || {};
  } catch {
    return {};
  }
}

function writeAll(tokens) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(tokens));
  } catch {
    // Storage is blocked or full: the claim stands but cannot be undone here.
  }
}

export function getClaimToken(itemId) {
  return readAll()[itemId] || null;
}

export function saveClaimToken(itemId, token) {
  writeAll({ ...readAll(), [itemId]: token });
}

export function removeClaimToken(itemId) {
  const tokens = readAll();
  delete tokens[itemId];
  writeAll(tokens);
}

/**
 * How a draw no longer fits the members of its group, after somebody was added
 * or removed. Returns a list of { type, name }.
 */
export function drawProblems(members, assignments) {
  const givers = new Set(assignments.map((a) => a.giver_id));
  const receivers = new Set(assignments.map((a) => a.receiver_id));
  const problems = [];

  for (const { id, name } of members) {
    if (!givers.has(id) && !receivers.has(id)) problems.push({ type: 'notInDraw', name });
    else if (!givers.has(id)) problems.push({ type: 'noRecipient', name });
    else if (!receivers.has(id)) problems.push({ type: 'noGiver', name });
  }

  const memberIds = new Set(members.map((m) => m.id));
  const left = new Map();
  for (const a of assignments) {
    if (!memberIds.has(a.giver_id)) left.set(a.giver_id, a.giver_name);
    if (!memberIds.has(a.receiver_id)) left.set(a.receiver_id, a.receiver_name);
  }
  for (const name of left.values()) problems.push({ type: 'leftGroup', name });
  return problems;
}

import { describe, expect, it } from 'vitest';
import { drawProblems } from '../src/utils/drawProblems';

const people = ['Anna', 'Bo', 'Cia', 'Dan'].map((name) => ({ id: name[0], name }));
const pair = (giver, receiver) => ({
  giver_id: giver[0],
  giver_name: giver,
  receiver_id: receiver[0],
  receiver_name: receiver,
});
const draw = [pair('Anna', 'Bo'), pair('Bo', 'Cia'), pair('Cia', 'Anna')];

describe('drawProblems', () => {
  it('finds nothing when everybody gives and receives', () => {
    expect(drawProblems(people.slice(0, 3), draw)).toEqual([]);
  });

  it('names people who were added or removed after the draw', () => {
    const [anna, , cia, dan] = people;
    expect(drawProblems([anna, cia, dan], draw)).toEqual([
      { type: 'notInDraw', name: 'Dan' },
      { type: 'leftGroup', name: 'Bo' },
    ]);
  });

  it('names people who only give or only receive', () => {
    expect(drawProblems(people.slice(0, 2), [pair('Anna', 'Bo')])).toEqual([
      { type: 'noGiver', name: 'Anna' },
      { type: 'noRecipient', name: 'Bo' },
    ]);
  });
});

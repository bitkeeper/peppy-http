import { expect, test } from 'vitest';
import { linearStep, linearVisible, NeedlePosition } from './position';
import { meterNames } from './rotation';
import type { CircularMeter, Direction, LinearMeter } from './types';

const image = { src: 'i.png', width: 100, height: 40 };
const base = { x: 0, y: 0, screenBackground: null, background: image, foreground: null, indicator: image };

test('needle moves in whole degrees and stays within its angles', () => {
  const needle = { channel: 2 as const, x: 0, y: 0, start: 45, stop: -45, flip: false };
  const meter: CircularMeter = { ...base, type: 'circular', needles: [needle], stepsPerDegree: 2, distance: 10, range: 90 };
  const position = new NeedlePosition(meter, needle);
  expect(position.angle).toBe(45);
  expect(position.set(1)).toBe(false); // 0.9 degree
  expect(position.set(50)).toBe(true);
  expect(position.angle).toBe(0.5); // one sub-step short, as in PeppyMeter
  expect(position.set(50.5)).toBe(false);
  position.set(100);
  position.set(200);
  expect(position.angle).toBeGreaterThanOrEqual(-45);
  position.set(0);
  expect(position.angle).toBeLessThanOrEqual(45);
});

test('moves tells whether set does anything, for every jump', () => {
  const needle = { channel: 2 as const, x: 0, y: 0, start: 45, stop: -45, flip: false };
  const meter: CircularMeter = { ...base, type: 'circular', needles: [needle], stepsPerDegree: 2, distance: 10, range: 90 };
  for (let from = 0; from <= 100; from += 1.7) {
    for (let to = 0; to <= 100; to += 1.3) {
      const position = new NeedlePosition(meter, needle);
      position.set(from);
      const { angle } = position;
      const moves = position.moves(to);
      expect(position.angle).toBe(angle);
      if (!moves) {
        expect(position.set(to)).toBe(false);
        expect(position.angle).toBe(angle);
      }
    }
  }
});

function linear(direction: Direction, single = false): LinearMeter {
  const indicators = [{ channel: 0 as const, x: 10, y: 5, flip: false }, { channel: 1 as const, x: 200, y: 5, flip: true }];
  return { ...base, type: 'linear', direction, single, lengths: [1, 10, 20, 50], indicators };
}

test('linear steps', () => {
  expect([0, 24.9, 25, 74, 100].map((level) => linearStep(linear('left-right'), level))).toEqual([0, 0, 1, 2, 3]);
});

test.each<[Direction, number, object]>([
  ['left-right', 0, { x: 0, width: 20, left: 10, top: 5 }],
  ['right-left', 0, { x: 80, width: 20, left: 90 }],
  ['bottom-top', 0, { y: 20, height: 20, top: 25 }],
  ['top-bottom', 0, { y: 0, height: 20, top: 5 }],
  ['edges-center', 1, { x: 80, width: 20, left: 180 }],
  ['center-edges', 0, { x: 80, width: 20, left: -10 }],
])('%s', (direction, channel, expected) => {
  const meter = linear(direction);
  expect(linearVisible(meter, meter.indicators[channel], 2)).toMatchObject(expected);
});

test('a single indicator moves as a whole', () => {
  const meter = linear('left-right', true);
  expect(linearVisible(meter, meter.indicators[0], 2)).toMatchObject({ x: 0, width: 100, left: 30 });
});

test('rotation', () => {
  const take = (names: Generator<string>, n: number) => Array.from({ length: n }, () => names.next().value);
  expect(take(meterNames('random', ['a', 'b', 'c']), 3).sort()).toEqual(['a', 'b', 'c']);
  expect(take(meterNames('b, a, x', ['a', 'b']), 3)).toEqual(['b', 'a', 'b']);
  expect(() => meterNames('x', ['a']).next()).toThrow('Unknown meter');
});

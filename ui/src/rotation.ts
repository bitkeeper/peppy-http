// SPDX-License-Identifier: GPL-3.0-only
/** Which meters to show: one name, a list ("a,b") in order, or random with every meter once before repeating. */
export function* meterNames(choice: string, available: string[], random = Math.random): Generator<string, never> {
  const listed = choice.split(',').map((name) => name.trim()).filter((name) => available.includes(name));
  if (choice !== 'random') {
    if (!listed.length) throw new Error(`Unknown meter: ${choice}`);
    while (true) yield* listed;
  }
  while (true) {
    const left = [...available];
    while (left.length) yield left.splice(Math.floor(random() * left.length), 1)[0];
  }
}

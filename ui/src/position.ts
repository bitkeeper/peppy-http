// SPDX-License-Identifier: GPL-3.0-only
// Follows circular.py, needlefactory.py and linear.py of PeppyMeter,
// Copyright 2016-2024 PeppyMeter peppy.player@gmail.com
/** From level to position, the way PeppyMeter does it. No drawing here. */
import type { CircularMeter, Indicator, LinearMeter, Needle } from './types';

/** The angle of a needle in degrees, counter-clockwise. It remembers its position: PeppyMeter moves in whole degrees. */
export class NeedlePosition {
  private degree = 0;
  private index = 0;
  private readonly count: number;
  private readonly step: number;

  constructor(private readonly meter: CircularMeter, private readonly needle: Needle) {
    const { start, stop } = needle;
    this.count = Math.abs(stop - start) * meter.stepsPerDegree + 1;
    this.step = (stop > start ? 1 : -1) / meter.stepsPerDegree;
  }

  get angle(): number {
    return this.needle.start + this.index * this.step;
  }

  private target(level: number): number {
    return Math.min((level * this.meter.range) / 100, this.count - 1);
  }

  /** Whether `set` would do anything. Changes nothing itself. */
  moves(level: number): boolean {
    return Math.trunc(this.target(level)) !== this.degree;
  }

  /** True when the needle moved. */
  set(level: number): boolean {
    if (!this.moves(level)) return false;
    const target = this.target(level);
    const steps = this.meter.stepsPerDegree;
    const moved = Math.trunc(Math.abs(target - this.degree)) * steps;
    const index = this.degree * steps + (moved > 0 ? moved - 1 : 0) * Math.sign(target - this.degree);
    this.degree = Math.trunc(target);
    const previous = this.index;
    this.index = Math.min(index, this.count - 1);
    return this.index !== previous;
  }
}

/** Index in `lengths` for a level. */
export function linearStep(meter: LinearMeter, level: number): number {
  return Math.min(Math.trunc(level / (100 / meter.lengths.length)), meter.lengths.length - 1);
}

/** The visible part of the indicator image (image coordinates) and where it goes, relative to the meter. */
export interface Visible { x: number; y: number; width: number; height: number; left: number; top: number }

export function linearVisible(meter: LinearMeter, indicator: Indicator, step: number): Visible {
  const { width, height } = meter.indicator;
  const length = meter.lengths[step];
  const isLeft = indicator.channel === 0;
  const all: Visible = { x: 0, y: 0, width, height, left: indicator.x, top: indicator.y };
  const { direction } = meter;

  if (meter.single) {
    switch (direction) {
      case 'left-right': return { ...all, left: all.left + length };
      case 'right-left': return { ...all, left: all.left - length };
      case 'bottom-top': return { ...all, top: all.top - length };
      case 'top-bottom': return { ...all, top: all.top + length };
      case 'center-edges': return { ...all, left: all.left + (isLeft ? -length : length) };
      case 'edges-center': return { ...all, left: all.left + (isLeft ? length : -length) };
    }
  }
  const w = Math.min(length, width);
  const h = Math.min(length, height);
  switch (direction) {
    case 'left-right': return { ...all, width: w };
    case 'right-left': return { ...all, width: w, x: width - w, left: all.left + width - w };
    case 'bottom-top': return { ...all, height: h, y: height - h, top: all.top + height - h };
    case 'top-bottom': return { ...all, height: h };
    case 'edges-center':
      if (isLeft) return { ...all, width: w };
      // PeppyMeter only moves the right indicator along when its image is flipped
      return { ...all, width: w, x: width - w, left: all.left - (indicator.flip ? w : 0) };
    case 'center-edges':
      return isLeft ? { ...all, width: w, x: width - w, left: all.left - w } : { ...all, width: w };
  }
}

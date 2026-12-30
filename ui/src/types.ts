// SPDX-License-Identifier: GPL-3.0-only
/** left, right, mono; 0-100 */
export type Levels = [number, number, number];

export interface Image { src: string; width: number; height: number }

interface MeterBase {
  x: number;
  y: number;
  screenBackground: Image | null;
  background: Image;
  foreground: Image | null;
  indicator: Image;
}

export interface Needle { channel: 0 | 1 | 2; x: number; y: number; start: number; stop: number; flip: boolean }

export interface CircularMeter extends MeterBase {
  type: 'circular';
  needles: Needle[];
  stepsPerDegree: number;
  distance: number;
  range: number;
}

export type Direction = 'left-right' | 'right-left' | 'bottom-top' | 'top-bottom' | 'edges-center' | 'center-edges';

export interface Indicator { channel: 0 | 1; x: number; y: number; flip: boolean }

export interface LinearMeter extends MeterBase {
  type: 'linear';
  direction: Direction;
  single: boolean;
  lengths: number[];
  indicators: Indicator[];
}

export type Meter = CircularMeter | LinearMeter;

export interface SkinFolder { name: string; width: number; height: number; meters: Record<string, Meter> }

export interface Overview {
  folders: { name: string; width: number; height: number; meters: string[] }[];
  defaults: { folder: string; meter: string; interval: number };
}

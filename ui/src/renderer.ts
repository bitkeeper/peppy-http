// SPDX-License-Identifier: GPL-3.0-only
/** Draws one meter as image layers in an element. Only transforms change, so the browser doesn't repaint. */
import { linearStep, linearVisible, NeedlePosition } from './position';
import type { CircularMeter, Image, Levels, LinearMeter, Meter } from './types';

interface Update {
  /** Whether these levels need a draw. */
  moves(levels: Levels): boolean;
  draw(levels: Levels): void;
}

export class Renderer {
  private updates: Update[] = [];

  constructor(private readonly stage: HTMLElement) {}

  /** Loads the images first and then replaces the meter. */
  async show(meter: Meter, url: (file: string) => string): Promise<void> {
    const updates: Update[] = [];
    const images: HTMLImageElement[] = [];
    const image = (img: Image, x: number, y: number, moving = false) => {
      const element = new Image(img.width, img.height);
      element.src = url(img.src);
      element.alt = '';
      element.draggable = false;
      element.style.left = `${x}px`;
      element.style.top = `${y}px`;
      if (moving) element.className = 'moving';
      images.push(element);
      return element;
    };
    const layers: HTMLElement[] = [];
    if (meter.screenBackground) layers.push(image(meter.screenBackground, 0, 0));
    layers.push(image(meter.background, meter.x, meter.y));
    if (meter.type === 'circular') this.circular(meter, image, layers, updates);
    else this.linear(meter, image, layers, updates);
    if (meter.foreground) layers.push(image(meter.foreground, meter.x, meter.y));

    await Promise.all(images.map((element) => element.decode()));
    this.stage.replaceChildren(...layers);
    this.updates = updates;
  }

  /** Many levels are too close to the last ones to move anything: they don't need a frame. */
  moves(levels: Levels): boolean {
    return this.updates.some((update) => update.moves(levels));
  }

  setLevels(levels: Levels) {
    for (const update of this.updates) update.draw(levels);
  }

  private circular(meter: CircularMeter, image: (i: Image, x: number, y: number, m?: boolean) => HTMLElement,
                   layers: HTMLElement[], updates: Update[]) {
    const { width, height } = meter.indicator;
    for (const needle of meter.needles) {
      // at 0 degrees the needle's centre is `distance` above the pivot
      const pivot = height / 2 + meter.distance;
      const element = image(meter.indicator, meter.x + needle.x - width / 2, meter.y + needle.y - pivot, true);
      element.style.transformOrigin = `50% ${pivot}px`;
      const position = new NeedlePosition(meter, needle);
      const draw = () => {
        element.style.transform = `rotate(${-position.angle}deg)${needle.flip ? ' scaleX(-1)' : ''}`;
      };
      draw();
      updates.push({
        moves: (levels) => position.moves(levels[needle.channel]),
        draw: (levels) => { if (position.set(levels[needle.channel])) draw(); },
      });
      layers.push(element);
    }
  }

  private linear(meter: LinearMeter, image: (i: Image, x: number, y: number, m?: boolean) => HTMLElement,
                 layers: HTMLElement[], updates: Update[]) {
    const { width, height } = meter.indicator;
    for (const indicator of meter.indicators) {
      // a window of the image's size slides over the image, which slides back by the same distance
      const clip = document.createElement('div');
      clip.className = 'clip moving';
      clip.style.width = `${width}px`;
      clip.style.height = `${height}px`;
      const element = image(meter.indicator, 0, 0, true);
      clip.append(element);
      let current = -1;
      const stepOf = (levels: Levels) => linearStep(meter, levels[indicator.channel]);
      const draw = (levels: Levels) => {
        const step = stepOf(levels);
        if (step === current) return;
        current = step;
        const v = linearVisible(meter, indicator, step);
        // the visible part touches the start of the image (x = 0) or its end
        const x = v.x === 0 ? v.left + v.width - width : v.left;
        const y = v.y === 0 ? v.top + v.height - height : v.top;
        clip.style.transform = `translate(${meter.x + x}px, ${meter.y + y}px)`;
        element.style.transform =
          `translate(${v.left - v.x - x}px, ${v.top - v.y - y}px)${indicator.flip ? ' scaleX(-1)' : ''}`;
      };
      draw([0, 0, 0]);
      updates.push({ moves: (levels) => stepOf(levels) !== current, draw });
      layers.push(clip);
    }
  }
}

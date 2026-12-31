<script lang="ts">
  import { Fireworks, type Bang, type Show } from './fireworks';

  let { show, onbang }: { show: Show | null; onbang?: (what: Bang) => void } = $props();

  let canvas: HTMLCanvasElement;
  let fireworks: Fireworks | null = null;
  let frame = 0;
  let before = 0;

  $effect(() => {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    if (!show) {
      fireworks?.stop();
      return;
    }
    canvas.width = canvas.clientWidth;
    canvas.height = canvas.clientHeight;
    fireworks = new Fireworks(show, canvas.width / canvas.height, (what) => onbang?.(what));
    before = performance.now();
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(draw);
  });

  $effect(() => () => cancelAnimationFrame(frame));

  function draw(time: number) {
    if (!fireworks) return;
    // The window may have gone to full screen since the last frame.
    if (canvas.width !== canvas.clientWidth || canvas.height !== canvas.clientHeight) {
      canvas.width = canvas.clientWidth;
      canvas.height = canvas.clientHeight;
    }
    fireworks.step(Math.min((time - before) / 1000, 0.05));
    before = time;

    const context = canvas.getContext('2d')!;
    const unit = canvas.height;
    context.clearRect(0, 0, canvas.width, canvas.height);
    context.globalCompositeOperation = 'lighter';
    context.lineCap = 'round';
    for (const spark of fireworks.sparks) {
      const left = 1 - spark.age / spark.life;
      context.globalAlpha = Math.min(1, left * 1.6);
      context.strokeStyle = spark.color;
      context.lineWidth = unit * 0.0042 * spark.size * (0.5 + left * 0.5);
      context.beginPath();
      context.moveTo(spark.x * unit, spark.y * unit);
      context.lineTo((spark.x - spark.vx * 0.09) * unit, (spark.y - spark.vy * 0.09) * unit);
      context.stroke();
    }
    if (!fireworks.done) frame = requestAnimationFrame(draw);
  }
</script>

<canvas bind:this={canvas!} data-show={show} aria-hidden="true"></canvas>

<style>
  canvas {
    position: absolute;
    inset: 0;
    z-index: 1;
    width: 100%;
    height: 100%;
    pointer-events: none;
  }
</style>

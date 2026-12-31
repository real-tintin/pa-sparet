<script lang="ts">
  import { onMount } from 'svelte';
  import { LOOKS, type Look } from './themes';

  let {
    moving,
    dusk = 0,
    look = LOOKS.standard,
    onchuff,
  }: {
    moving: boolean;
    dusk?: number;
    look?: Look;
    onchuff?: (strong: boolean) => void;
  } = $props();

  const W = 1920;
  const RAIL = 900;
  const TOP_SPEED = 560;
  const WHEEL = 46;
  const PUFFS = 34;
  const CHIMNEY = { x: 1303, y: 655 };

  // --- scenery: every layer is one tile that joins up with itself ---

  function random(seed: number) {
    return () => {
      seed = (seed * 16807) % 2147483647;
      return seed / 2147483647;
    };
  }

  function ridge(base: number, waves: [number, number, number][]) {
    return (x: number) =>
      base -
      waves.reduce(
        (sum, [count, height, phase]) =>
          sum + Math.sin((x / W) * Math.PI * 2 * count + phase) * height,
        0,
      );
  }

  function land(height: (x: number) => number) {
    let path = `M0 1080`;
    for (let x = 0; x <= W; x += 24) path += `L${x} ${height(x).toFixed(1)}`;
    return `${path}L${W} 1080Z`;
  }

  function spruces(height: (x: number) => number, count: number, size: number, seed: number) {
    const next = random(seed);
    let path = '';
    for (let i = 0; i < count; i++) {
      const tall = size * (0.65 + next() * 0.7);
      const wide = tall * 0.24;
      const x = wide + next() * (W - wide * 2);
      const y = height(x) + 8;
      path += `M${x.toFixed(0)} ${(y - tall).toFixed(0)}`;
      for (const [w, h] of [
        [0.5, 0.62],
        [0.22, 0.6],
        [0.78, 0.33],
        [0.4, 0.31],
        [1, 0],
      ]) {
        path += `L${(x + wide * w).toFixed(0)} ${(y - tall * h).toFixed(0)}`;
      }
      path += `L${(x - wide).toFixed(0)} ${y.toFixed(0)}`;
      for (const [w, h] of [
        [0.4, 0.31],
        [0.78, 0.33],
        [0.22, 0.6],
        [0.5, 0.62],
      ]) {
        path += `L${(x - wide * w).toFixed(0)} ${(y - tall * h).toFixed(0)}`;
      }
      path += 'Z';
    }
    return path;
  }

  const far = ridge(610, [
    [2, 46, 0.4],
    [5, 18, 1.7],
  ]);
  const middle = ridge(715, [
    [1, 30, 2.1],
    [3, 24, 0.3],
  ]);
  const near = ridge(838, [
    [2, 14, 1.1],
    [3, 8, 3.2],
  ]);
  const farLand = land(far);
  const middleLand = land(middle);
  const nearLand = land(near);
  const middleTrees = spruces(middle, 64, 110, 7);
  const nearTrees = spruces(near, 15, 175, 23);
  const cottages = [330, 1240, 1400].map((x) => ({ x, y: near(x) + 10 }));

  const nextStar = random(41);
  const stars = Array.from({ length: 130 }, () => ({
    x: nextStar() * W,
    y: nextStar() * 600,
    r: 0.8 + nextStar() ** 3 * 2.4,
    opacity: 0.35 + nextStar() * 0.6,
  }));

  const coaches = [-60, 340];
  const bogies = [58, 118, 262, 322];

  // --- animation: written straight to the elements, sixty times a second ---

  const layers: Record<string, Element> = {};
  const wheels: SVGGElement[] = [];
  const puffs: Element[] = [];
  let rod: SVGGElement;
  let train: SVGGElement;

  const layer = (name: string) => (element: Element) => void (layers[name] = element);

  onMount(() => {
    const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
    let distance = 0;
    let speed = moving ? TOP_SPEED : 0;
    let before = performance.now();
    let frame = 0;
    let lastStroke = 0;
    let nextPuff = 0;
    const smoke = Array.from({ length: PUFFS }, () => ({ x: 0, y: 0, age: 9, life: 1, size: 0 }));

    const shift = (name: string, rate: number, width = W) =>
      layers[name]?.setAttribute('transform', `translate(${-((distance * rate) % width)} 0)`);

    function draw(time: number) {
      const dt = Math.min((time - before) / 1000, 0.05);
      before = time;
      const target = moving ? TOP_SPEED * (calm ? 0.15 : 1) : 0;
      speed += (target - speed) * Math.min(1, dt * (moving ? 0.9 : 2.2));
      if (!moving && speed < 2) speed = 0;
      distance += speed * dt;

      shift('far', 0.06);
      shift('middle', 0.22);
      shift('near', 0.6);
      shift('poles', 0.85, 480);
      shift('track', 1, 48);

      const angle = distance / WHEEL;
      wheels.forEach((wheel) => {
        wheel?.setAttribute('transform', `rotate(${(distance / Number(wheel.dataset.r)) * 57.3})`);
      });
      rod.setAttribute('transform', `translate(${Math.cos(angle) * 24} ${Math.sin(angle) * 24})`);
      train.setAttribute(
        'transform',
        `translate(0 ${speed ? Math.sin(distance / 37) * 1.4 * (speed / TOP_SPEED) : 0})`,
      );

      const stroke = Math.floor(angle / (Math.PI / 2));
      if (stroke !== lastStroke && speed > 30) {
        lastStroke = stroke;
        // At full speed every stroke would blur into noise.
        if (stroke % 2 === 0) onchuff?.(stroke % 8 === 0);
        if (!calm) puff(0.9 + Math.random() * 0.6, 26);
      } else if (!speed && !calm && time > nextPuff) {
        nextPuff = time + 420;
        puff(1.6, 15);
      }
      smoke.forEach((p, i) => {
        p.age += dt;
        const part = p.age / p.life;
        if (part >= 1) return puffs[i]?.setAttribute('opacity', '0');
        p.x -= (speed * 0.75 + 12) * dt;
        p.y -= (95 - part * 60) * dt;
        puffs[i]?.setAttribute('cx', p.x.toFixed(1));
        puffs[i]?.setAttribute('cy', p.y.toFixed(1));
        puffs[i]?.setAttribute('r', (p.size * (1 + part * 3.2)).toFixed(1));
        puffs[i]?.setAttribute('opacity', (0.62 * (1 - part)).toFixed(2));
      });
      frame = requestAnimationFrame(draw);
    }

    function puff(life: number, size: number) {
      const free = smoke.find((p) => p.age >= p.life);
      if (free) Object.assign(free, { ...CHIMNEY, age: 0, life: life * 1.5, size });
    }

    frame = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(frame);
  });
</script>

{#snippet wheel(x: number, r: number, spokes: number)}
  <g transform="translate({x} {RAIL - r})">
    <g {@attach (element: Element) => void wheels.push(element as SVGGElement)} data-r={r}>
      <circle {r} fill="#241b14" />
      <circle r={r - 7} fill="none" stroke="#a22c1d" stroke-width="6" />
      {#each { length: spokes }, i (i)}
        <line
          y2={r - 8}
          stroke="#a22c1d"
          stroke-width="4"
          transform="rotate({(i * 360) / spokes})"
        />
      {/each}
      <circle r={r * 0.2} fill="#d2a24c" />
    </g>
  </g>
{/snippet}

<div class="scene" aria-hidden="true">
  <div style:background={look.sky}></div>
  <div class="late" style:background={look.lateSky} style:opacity={dusk}></div>
  <svg viewBox="0 0 {W} 1080" preserveAspectRatio="xMidYMax slice">
    <defs>
      <linearGradient id="boiler" x2="0" y2="1">
        <stop offset="0" stop-color="#1c4a3c" />
        <stop offset=".3" stop-color="#3c7f69" />
        <stop offset="1" stop-color="#0f2b23" />
      </linearGradient>
      <linearGradient id="brass" x2="0" y2="1">
        <stop offset="0" stop-color="#f5dc9b" />
        <stop offset=".5" stop-color="#d2a24c" />
        <stop offset="1" stop-color="#7d571b" />
      </linearGradient>
      <linearGradient id="iron" x2="0" y2="1">
        <stop offset="0" stop-color="#58504a" />
        <stop offset="1" stop-color="#1b1613" />
      </linearGradient>
    </defs>

    {#if look.stars}
      <g fill="#fff">
        {#each stars as { x, y, r, opacity }, i (i)}<circle cx={x} cy={y} {r} {opacity} />{/each}
      </g>
    {/if}
    <circle cx="1500" cy={330 + dusk * 260} r="74" fill={look.sun} opacity=".85" class="sun" />

    <g {@attach layer('far')}>
      {#each [0, W] as x (x)}
        <path d={farLand} transform="translate({x} 0)" fill={look.far} />
      {/each}
    </g>
    <g {@attach layer('middle')}>
      {#each [0, W] as x (x)}
        <g transform="translate({x} 0)">
          <path d={middleTrees} fill={look.middleTrees} />
          <path d={middleLand} fill={look.middleLand} />
        </g>
      {/each}
    </g>
    <g {@attach layer('near')}>
      {#each [0, W] as x (x)}
        <g transform="translate({x} 0)">
          <path d={nearTrees} fill={look.nearTrees} />
          {#each cottages as { x: cx, y } (cx)}
            <g transform="translate({cx} {y})">
              <path d="M62-84v-34h14v40z" fill="#6b4a3a" />
              <path d="M0-52h104V0H0z" fill="#9c3022" />
              <path d="M-9-50 52-96l61 46z" fill="#3b2c26" />
              {#if look.snow}<path d="M-9-50 52-96l61 46H98L52-82 6-50z" fill="#f3f7fc" />{/if}
              <path d="M0-52h5V0H0zM99-52h5V0h-5z" fill="#f2e6c9" />
              <path d="M16-40h22v20H16zM66-40h22v20H66z" fill={look.windows} />
              <path d="M44-34h16V0H44z" fill="#33463c" />
            </g>
          {/each}
          <path d={nearLand} fill={look.nearLand} />
        </g>
      {/each}
    </g>
    <g {@attach layer('poles')} stroke="#3a2b20" fill="none">
      {#each { length: 6 }, i (i)}
        <g transform="translate({i * 480} 0)">
          <path d="M60 900V560M32 580h56M38 602h44" stroke-width="8" />
          <path d="M34 576q240 66 480 0M86 576q240 66 480 0" stroke-width="2" opacity=".6" />
        </g>
      {/each}
    </g>

    <!-- Ballast, sleepers and rail -->
    <path d="M0 1080V918h{W}v162z" fill={look.bank} />
    <path d="M0 946V906h{W}v40z" fill={look.ballast} />
    <g {@attach layer('track')}>
      {#each { length: 42 }, i (i)}
        <rect x={i * 48} y="908" width="26" height="13" rx="2" fill="#38291d" />
      {/each}
    </g>
    <rect y={RAIL} width={W} height="8" fill="#8f8a84" />
    <rect y={RAIL} width={W} height="2.5" fill="#d8d3ca" />

    <g fill="#f6f1e6">
      {#each { length: PUFFS }, i (i)}
        <circle {@attach (element: Element) => void (puffs[i] = element)} opacity="0" />
      {/each}
    </g>

    <g {@attach (element: Element) => void (train = element as SVGGElement)}>
      {#each coaches as start (start)}
        <g transform="translate({start} 0)">
          <path d="M372 838h44v9h-44z" fill="#1b1613" />
          <path d="M4 700q0-26 30-26h312q30 0 30 26z" fill="#3a302a" />
          <path d="M8 700h364v142H8z" fill="#7a2318" />
          <path d="M8 700h364v74H8z" fill="#ecdcb4" />
          <path d="M8 772h364v5H8zM8 832h364v4H8z" fill="url(#brass)" />
          {#each [30, 96, 162, 228, 294] as x (x)}
            <rect {x} y="712" width="50" height="48" rx="6" fill="#4a2c1c" />
            <rect x={x + 5} y="717" width="40" height="38" rx="4" fill="#ffd98a" />
          {/each}
          <path d="M14 842h352v14H14z" fill="#1b1613" />
        </g>
      {/each}

      <!-- Tender -->
      <path d="M764 838h40v9h-40z" fill="#1b1613" />
      <path d="M766 742q20-40 52-30 24-26 56-6 32-14 48 36z" fill="#16120f" />
      <path d="M752 738h180v100H752z" fill="url(#boiler)" />
      <path d="M764 750h156v76H764z" fill="none" stroke="url(#brass)" stroke-width="3" />
      <path d="M748 836h196v16H748z" fill="#1b1613" />

      <!-- Engine -->
      <path d="M940 812h430v16H940z" fill="#a22c1d" />
      <path d="M1082 706h190v98h-190z" fill="url(#boiler)" />
      <path d="M1266 700h74v108h-74z" fill="url(#iron)" />
      <path d="M1340 712q16 42 0 86z" fill="#0f0c0a" />
      <path d="M1112 706h8v98h-8zM1180 706h8v98h-8zM1252 706h8v98h-8z" fill="url(#brass)" />
      <path d="M1284 702v-34h-8l-6-16h66l-6 16h-8v34z" fill="url(#iron)" />
      <path d="M1268 650h70v8h-70z" fill="url(#brass)" />
      <path d="M1196 706v-18q0-28 24-28t24 28v18z" fill="url(#brass)" />
      <path d="M1136 706v-12q0-12 14-12t14 12v12z" fill="url(#iron)" />
      <path d="M1338 716h22v28h-22z" fill="url(#brass)" />
      <circle cx="1358" cy="730" r="9" fill="#fff3c4" />
      <path d="M950 676h140v144H950z" fill="url(#boiler)" />
      <path d="M934 664q84-26 168 0v14H934z" fill="#241b14" />
      <path d="M972 694h42v46h-42zM1030 694h42v46h-42z" fill="url(#brass)" />
      <path d="M977 699h32v36h-32zM1035 699h32v36h-32z" fill="#ffd98a" />
      <path d="M1286 806h72v42h-72z" fill="url(#iron)" />
      <path d="M1362 806h14v44h-14zM1376 820h16v-8h8v26h-8v-8h-16z" fill="#1b1613" />

      {#each coaches as start (start)}
        {#each bogies as x (x)}{@render wheel(start + x, 24, 6)}{/each}
      {/each}
      {#each [790, 896] as x (x)}{@render wheel(x, 30, 8)}{/each}
      {#each [1010, 1112, 1214] as x (x)}{@render wheel(x, WHEEL, 12)}{/each}
      {#each [1298, 1350] as x (x)}{@render wheel(x, 24, 8)}{/each}
      <g {@attach (element: Element) => void (rod = element as SVGGElement)}>
        <rect x="1002" y="849" width="220" height="10" rx="5" fill="#cfc8bb" stroke="#4a423a" />
        {#each [1010, 1112, 1214] as x (x)}<circle cx={x} cy="854" r="8" fill="#8f8a84" />{/each}
        <path d="M1214 850 1320 834v8L1214 858z" fill="#b5aea2" />
      </g>
    </g>
  </svg>
  <div class="night" style:opacity={dusk * 0.5}></div>
</div>

<style>
  .scene,
  .scene > * {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
  }

  .scene {
    overflow: hidden;
  }

  .night {
    background: #101a2c;
    mix-blend-mode: multiply;
  }

  .late,
  .night {
    transition: opacity 3s;
  }

  .sun {
    transition: cy 3s;
  }
</style>

import {
  devices,
  expect,
  test as base,
  type APIRequestContext,
  type Browser,
  type Page,
} from '@playwright/test';

/** Wraps one game night: a host, a TV and any number of phones, each in its own browser. */
export class Night {
  private cleanups: (() => Promise<void>)[] = [];

  constructor(private browser: Browser) {}

  private async open(path: string, phone = false, prepare?: () => void) {
    const { viewport, deviceScaleFactor, hasTouch, isMobile } = devices['iPhone 15'];
    const iphone = { viewport, deviceScaleFactor, hasTouch, isMobile };
    const context = await this.browser.newContext(phone ? iphone : {});
    this.cleanups.push(() => context.close());
    const page = await context.newPage();
    const errors: string[] = [];
    page.on('pageerror', (error) => errors.push(error.message));
    this.cleanups.push(async () => expect(errors, `errors on ${path}`).toEqual([]));
    if (prepare) await page.addInitScript(prepare);
    await page.goto(path);
    return page;
  }

  async host() {
    const page = await this.open('/host');
    page.on('dialog', (dialog) => void dialog.accept());
    await page.getByLabel('Värdkod').fill(process.env.HOST_PIN ?? '246810');
    await page.getByRole('button', { name: 'Logga in' }).click();
    await expect(page.getByRole('heading', { name: 'Mina spel' })).toBeVisible();
    return new Host(page);
  }

  async tv(prepare?: () => void) {
    const page = await this.open('/tv', false, prepare);
    await page.getByRole('button', { name: 'Starta tv-vyn med ljud' }).click();
    return page;
  }

  async phone(pin: string, name: string) {
    const page = await this.open(`/play?pin=${pin}`, true);
    await page.getByLabel('Lagets namn').fill(name);
    await page.getByRole('button', { name: 'Gå med' }).click();
    // Either in, or told why not.
    await expect(page.locator('header').or(page.getByRole('alert'))).toBeVisible();
    return new Phone(page);
  }

  async end() {
    for (const cleanup of this.cleanups.reverse()) await cleanup();
  }
}

export class Host {
  constructor(readonly page: Page) {}

  get api(): APIRequestContext {
    return this.page.request;
  }

  /** Put a game in place without clicking through the editor, and start it. */
  async start(title: string, rounds: object[], extra = {}) {
    const { id } = await (await this.api.post('/api/games')).json();
    const saved = await this.api.put(`/api/games/${id}`, {
      data: { id, title, rounds, ...extra },
    });
    expect(await saved.json()).toMatchObject({ problems: [] });
    await this.page.goto('/host#spel');
    await this.page.reload();
    await this.startFromList(title);
  }

  async startFromList(title: string) {
    const card = this.page.getByRole('listitem').filter({ hasText: title }).first();
    await card.getByRole('button', { name: 'Starta' }).click();
    await this.phase('lobby');
  }

  async phase(phase: string) {
    await expect(this.page.locator(`section[data-phase="${phase}"]`)).toBeVisible();
  }

  /** Press the big button and wait until the game has moved on. */
  async next(expected: string, label?: string | RegExp) {
    const button = this.page.getByTestId('next');
    if (label) await expect(button).toHaveText(label);
    await button.click();
    await this.phase(expected);
  }

  async upload(data: Buffer, name: string) {
    const response = await this.api.post('/api/media', {
      multipart: { file: { name, mimeType: 'application/octet-stream', buffer: data } },
    });
    return (await response.json()).name as string;
  }
}

export class Phone {
  constructor(readonly page: Page) {}

  get handle() {
    return this.page.getByRole('button', { name: 'Dra i bromsen' });
  }

  async answer(text: string) {
    await this.page.getByLabel('Ert svar').fill(text);
    await this.page.getByRole('button', { name: 'Lås svaret' }).click();
    await expect(this.page.getByText('Ert svar är låst')).toBeVisible();
  }

  async brakeAndAnswer(text: string) {
    await this.handle.click();
    await this.answer(text);
  }
}

/** Everything the server has sent to a page, to check what it could have found out. */
export function wiretap(page: Page) {
  const frames: string[] = [];
  page.on('websocket', (socket) =>
    socket.on('framereceived', ({ payload }) => void frames.push(payload.toString())),
  );
  return () => frames.join('\n');
}

export const city = (answer: string, extra = {}) => ({
  kind: 'city',
  answer,
  clues: [10, 8, 6, 4, 2].map((points) => ({ points, text: `Ledtråd för ${points}` })),
  ...extra,
});

export const test = base.extend<{ night: Night }>({
  night: async ({ browser }, use) => {
    const night = new Night(browser);
    await use(night);
    await night.end();
  },
});

export { expect };

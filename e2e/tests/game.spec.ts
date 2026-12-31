import { city, expect, test, wiretap } from './night';

const pinOf = async (tv: import('@playwright/test').Page) =>
  (await tv.getByTestId('pin').textContent())!.trim();

test('teams join with the PIN and show up on the TV @webkit', async ({ night }) => {
  const host = await night.host();
  await host.start('Påstigning', [city('Paris')]);
  const tv = await night.tv();
  await expect(tv.getByAltText('QR-kod för att gå med')).toBeVisible();
  const pin = await pinOf(tv);

  await night.phone(pin, 'Ångloket');
  await night.phone(pin, 'Rälsbussen');
  await expect(tv.getByText('Ångloket')).toBeVisible();
  await expect(tv.getByText('Rälsbussen')).toBeVisible();

  const wrong = await night.phone(pin === '1111' ? '2222' : '1111', 'Fripassagerare');
  await expect(wrong.page.getByRole('alert')).toContainText('Fel PIN-kod');
});

test('a city journey from the first clue to the scoreboard @webkit', async ({ night }) => {
  const host = await night.host();
  await host.start('Resa', [city('Göteborg')]);
  const tv = await night.tv();
  const pin = await pinOf(tv);
  const a = await night.phone(pin, 'Alfa');
  const b = await night.phone(pin, 'Beta');

  await host.next('intro', 'Starta spelet');
  await expect(tv.getByRole('heading', { name: 'Vart är vi på väg?' })).toBeVisible();
  await host.next('clue', /Avgång/);
  await host.next('clue', 'Nästa ledtråd (8 p)');
  await expect(tv.getByTestId('points')).toContainText('8');

  await a.handle.click();
  await expect(tv.getByText('Alfa svarar för 8 poäng')).toBeVisible();
  await expect(b.page.getByText('Alfa har bromsat')).toBeVisible();
  await expect(host.page.getByTestId('next')).toBeDisabled();
  await a.answer('goteborg');
  await expect(tv.getByText('Låst på 8')).toBeVisible();

  await host.next('clue', 'Nästa ledtråd (6 p)');
  await expect(tv.getByTestId('points')).toContainText('6');
  await host.next('clue', 'Nästa ledtråd (4 p)');
  await expect(tv.getByTestId('points')).toContainText('4');
  await b.brakeAndAnswer('Götet');

  await host.next('clue', 'Nästa ledtråd (2 p)');
  await expect(tv.getByTestId('points')).toContainText('2');
  await host.next('judging', 'Avsluta resan');
  const verdicts = host.page.getByTestId('attempts');
  await expect(verdicts.getByRole('listitem').filter({ hasText: 'goteborg' })).toBeVisible();
  // The app doesn't know the nickname, but the host does.
  await verdicts
    .getByRole('listitem')
    .filter({ hasText: 'Götet' })
    .getByRole('button', { name: 'Rätt' })
    .click();

  await host.next('reveal', 'Visa rätt svar');
  await expect(tv.getByTestId('answer')).toHaveText('Göteborg');
  await expect(a.page.getByText('Rätt! +8 poäng')).toBeVisible();
  await expect(b.page.getByText('Rätt! +4 poäng')).toBeVisible();

  await host.next('scores', 'Visa ställningen');
  await expect(tv.getByTestId('scoreboard').getByRole('listitem')).toHaveText([
    /1\s*Alfa\s*8/,
    /2\s*Beta\s*4/,
  ]);
});

test('only one team gets the brake when two pull at once', async ({ night }) => {
  const host = await night.host();
  await host.start('Kapplöpning', [city('Rom')]);
  const pin = await pinOf(await night.tv());
  const phones = [await night.phone(pin, 'Alfa'), await night.phone(pin, 'Beta')];
  await host.next('intro');
  await host.next('clue');
  await Promise.all(phones.map((phone) => expect(phone.handle).toBeVisible()));

  // The slower phone may lose its button before the click lands, so don't wait for it for long.
  await Promise.all(phones.map((phone) => phone.handle.click({ timeout: 3000 }).catch(() => {})));

  await host.phase('braked');
  const count = () => Promise.all(phones.map((phone) => phone.page.getByLabel('Ert svar').count()));
  await expect.poll(async () => (await count()).sort()).toEqual([0, 1]);
  const fields = await count();
  const winner = phones[fields.indexOf(1)];
  const loser = phones[fields.indexOf(0)];
  await expect(loser.page.getByText('har bromsat. Tåget står still.')).toBeVisible();
  await winner.answer('Rom');
  await loser.brakeAndAnswer('Milano'); // the train rolls on for the other team
});

test('a clue has a time limit, and the clock stops for the brake', async ({ night }) => {
  const host = await night.host();
  await host.start('Tidtabell', [city('Lima', { seconds: 4 })]);
  const tv = await night.tv();
  const phone = await night.phone(await pinOf(tv), 'Alfa');
  await host.next('intro');
  await host.next('clue');
  for (const page of [tv, phone.page, host.page]) {
    await expect(page.getByRole('timer')).toBeVisible();
  }
  await expect(tv.getByTestId('points')).toContainText('8', { timeout: 10_000 });

  await phone.handle.click();
  await expect(tv.getByText('Alfa svarar för 8 poäng')).toBeVisible();
  await expect(tv.getByRole('timer')).toHaveCount(0);
  await tv.waitForTimeout(6500); // longer than the clue would have lasted
  await phone.answer('Lima');
  await expect(tv.getByText('Låst på 8')).toBeVisible();
  await expect(tv.getByTestId('points')).toContainText('6', { timeout: 10_000 });
});

test('answers stay secret until the reveal', async ({ night, browser }) => {
  const host = await night.host();
  await host.start('Hemligheter', [city('Reykjavik', { fact: 'Vulkanfakta' })]);
  const tvContext = await browser.newContext();
  const tv = await tvContext.newPage();
  const tvHeard = wiretap(tv);
  await tv.goto('/tv');
  const pin = await pinOf(tv);
  const a = await night.phone(pin, 'Alfa');
  const b = await night.phone(pin, 'Beta');
  const rivalHeard = wiretap(b.page);
  await b.page.reload(); // so the new connection is the one being listened to

  await host.next('intro');
  await host.next('clue');
  await a.brakeAndAnswer('Min hemliga gissning');
  await host.next('clue');
  await host.page.getByRole('button', { name: 'Avsluta resan nu' }).click();
  await host.phase('judging');
  await expect(b.page.getByText('Svaren är inne')).toBeVisible();

  for (const heard of [tvHeard(), rivalHeard()]) {
    expect(heard).toContain('Ledtråd för 8');
    expect(heard).not.toContain('Ledtråd för 6');
    for (const secret of ['Reykjavik', 'Vulkanfakta', 'Min hemliga gissning']) {
      expect(heard).not.toContain(secret);
    }
  }
  await host.next('reveal');
  await expect(tv.getByTestId('answer')).toHaveText('Reykjavik');
  await tvContext.close();
});

test('a phone comes back to its team after a reload and after losing the network', async ({
  night,
}) => {
  const host = await night.host();
  await host.start('Återkomst', [city('Wien')]);
  const pin = await pinOf(await night.tv());
  const phone = await night.phone(pin, 'Alfa');
  await host.next('intro');
  await host.next('clue');
  await phone.handle.click();
  await expect(phone.page.getByLabel('Ert svar')).toBeVisible();
  await phone.page.reload();
  await phone.answer('Wien');

  await phone.page.close();
  await expect(host.page.getByText('Telefonen är inte ansluten')).toBeVisible();

  // Another phone can take over the team when the host allows it.
  await host.page.getByRole('button', { name: 'Byt telefon' }).click();
  await expect(host.page.getByText('Väntar på ny telefon')).toBeVisible();
  const replacement = await night.phone(pin, 'Alfa');
  await expect(replacement.page.getByText('Ert svar är låst')).toBeVisible();
});

test('questions, music and Vem där from start to finish @webkit', async ({ night }) => {
  const host = await night.host();
  await host.page.reload();
  const image = await host.upload(
    Buffer.from(
      'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==',
      'base64',
    ),
    'bild.png',
  );
  const track = 'a'.repeat(22);
  await host.start('Allt möjligt', [
    {
      kind: 'questions',
      title: 'Om staden',
      questions: [
        { text: 'Vilken flod?', answer: 'Donau', points: 3, seconds: 60 },
        { text: 'Hinner ni?', answer: 'Ja', points: 2, seconds: 2 },
      ],
    },
    {
      kind: 'music',
      questions: [{ text: 'Vem sjunger?', answer: 'ABBA', spotify: track, cue: 'Börja vid 0:45' }],
    },
    {
      kind: 'person',
      answer: 'Greta Garbo',
      clues: [
        { points: 3, text: 'Jag vill vara ifred', image },
        { points: 1, image },
      ],
    },
  ]);
  const tv = await night.tv();
  const pin = await pinOf(tv);
  const a = await night.phone(pin, 'Alfa');
  const b = await night.phone(pin, 'Beta');

  await host.next('intro');
  await host.next('question', 'Visa frågan');
  await a.answer('Donau');
  await b.answer('Rhen');
  await host.phase('judging'); // closes by itself when everybody has answered
  await host.next('reveal');
  await expect(tv.getByText('✓ +3')).toBeVisible();
  await expect(tv.getByText('✗ 0')).toBeVisible();

  // What has been typed counts when the time runs out, even if nobody presses the button.
  await host.next('question', 'Nästa fråga');
  await a.page.getByLabel('Ert svar').fill('Ja');
  await host.phase('judging');
  await host.next('reveal');
  await expect(a.page.getByText('Rätt! +2 poäng')).toBeVisible();
  await expect(b.page.getByText('Ni lämnade inget svar.')).toBeVisible();
  await host.next('scores');

  await host.next('intro', 'Nästa omgång');
  await expect(host.page.getByRole('link', { name: 'Öppna i Spotify' })).toHaveAttribute(
    'href',
    `spotify:track:${track}`,
  );
  await expect(host.page.getByText('Börja vid 0:45')).toBeVisible();
  await host.next('question');
  await b.answer('Abba');
  await a.answer('Roxette');
  await host.next('reveal');
  await host.next('scores');

  await host.next('intro');
  await expect(tv.getByRole('heading', { name: 'Vem där?' })).toBeVisible();
  await host.next('clue');
  await expect(tv.getByAltText('Ledtråd')).toBeVisible();
  await b.brakeAndAnswer('Garbo, Greta');
  await host.next('clue');
  await expect(a.page.getByAltText('Ledtråd')).toBeVisible();
  await a.brakeAndAnswer('Greta Garbo');
  await host.next('judging');
  await host.page
    .getByRole('group', { name: 'Bedöm svaret från Beta' })
    .getByRole('button', { name: 'Rätt' })
    .click();
  await host.next('reveal');
  await host.next('scores');
  await host.next('finished', 'Till slutstationen');
  await expect(tv.getByRole('heading', { name: 'Slutstation' })).toBeVisible();
  await expect(tv.getByTestId('scoreboard').getByRole('listitem')).toHaveText([
    /1\s*Alfa\s*6/,
    /2\s*Beta\s*5/,
  ]);
});

test('questions about one song are asked, answered and revealed together @webkit', async ({
  night,
}) => {
  const host = await night.host();
  await host.start('En låt', [
    {
      kind: 'music',
      questions: [
        { text: 'Vad heter låten?', answer: 'Visan', points: 1, seconds: 0, cue: 'Spela' },
        { text: 'Vem sjunger?', answer: 'Alfa', points: 1, same_song: true },
        { text: 'Vilket land?', answer: 'Schweiz', points: 2, same_song: true },
      ],
    },
  ]);
  const tv = await night.tv();
  const pin = await pinOf(tv);
  const a = await night.phone(pin, 'Alfa');
  const b = await night.phone(pin, 'Beta');

  await host.next('intro');
  await host.next('question');
  for (const text of ['Vad heter låten?', 'Vem sjunger?', 'Vilket land?']) {
    await expect(tv.getByTestId('question')).toContainText(text);
    await expect(a.page.getByText(text)).toBeVisible();
  }

  // Enter moves to the next field instead of locking half the answers.
  await a.page.getByLabel('Vad heter låten?').fill('Visan');
  await a.page.keyboard.press('Enter');
  await a.page.keyboard.type('Beta');
  await a.page.getByLabel('Vilket land?').fill('schweitz');
  await a.page.getByRole('button', { name: 'Lås svaren' }).click();
  await expect(a.page.getByText('Era svar är låsta')).toBeVisible();
  await b.page.getByLabel('Vem sjunger?').fill('Alfa');
  await b.page.getByRole('button', { name: 'Lås svaren' }).click();

  await host.phase('judging');
  await host.page
    .getByRole('group', { name: 'Bedöm svaret från Alfa på delfråga 2' })
    .getByRole('button', { name: 'Rätt' })
    .click();
  await host.next('reveal');
  await expect(tv.getByTestId('answer')).toHaveText(['Visan', 'Alfa', 'Schweiz']);
  await expect(tv.getByText('+4')).toBeVisible();
  await expect(a.page.getByText('Rätt! +2 poäng')).toBeVisible();
  await expect(b.page.getByText('Ni lämnade inget svar.')).toHaveCount(2);
  await host.next('scores');
  await expect(host.page.getByTestId('score')).toHaveText(['4', '1']);
});

test('ten phones play together', async ({ night }) => {
  test.slow();
  const host = await night.host();
  await host.start('Fullsatt', [
    city('Oslo'),
    { kind: 'questions', questions: [{ text: 'Två plus två?', answer: '4', seconds: 0 }] },
  ]);
  const tv = await night.tv();
  const pin = await pinOf(tv);
  const phones = [];
  for (let n = 1; n <= 10; n++) phones.push(await night.phone(pin, `Vagn ${n}`));
  const late = await night.phone(pin, 'För sent');
  await expect(late.page.getByRole('alert')).toContainText('fullt');

  await host.next('intro');
  await host.next('clue');
  for (const phone of phones) await phone.brakeAndAnswer('Oslo');
  await host.page.getByRole('button', { name: 'Avsluta resan nu' }).click();
  await host.next('reveal');
  await expect(tv.getByText('✓ +10')).toHaveCount(10);
  await host.next('scores');
  await host.next('intro');
  await host.next('question');
  await Promise.all(phones.map((phone) => phone.answer('4')));
  await host.phase('judging');
  await host.next('reveal');
  await host.next('scores');
  await expect(tv.getByTestId('scoreboard').getByRole('listitem')).toHaveCount(10);
  await expect(tv.getByTestId('scoreboard')).toContainText('12');
});

test('teams pick a horn, and the TV plays it when they brake', async ({ night }) => {
  const host = await night.host();
  await host.start('Tutan', [city('Prag')]);
  // Listen in on what the page really plays. Every horn has its own length.
  const tv = await night.tv(() => {
    const played: number[] = [];
    Object.assign(window, { played });
    const start = AudioBufferSourceNode.prototype.start;
    AudioBufferSourceNode.prototype.start = function (...args) {
      if (this.buffer && !this.loop) played.push(this.buffer.duration);
      return start.apply(this, args);
    };
  });
  const played = () => tv.evaluate(() => (window as unknown as { played: number[] }).played);
  const pin = await pinOf(tv);
  const a = await night.phone(pin, 'Alfa');
  await expect(a.page.getByRole('button', { name: 'Djupa tutan', pressed: true })).toBeVisible();
  await expect.poll(async () => (await played()).length).toBe(1); // presented when they join

  await a.page.getByRole('button', { name: 'Leksakståget' }).click();
  await expect(a.page.getByRole('button', { name: 'Leksakståget', pressed: true })).toBeVisible();
  await expect.poll(async () => (await played()).length).toBe(2);
  await host.next('intro');
  await expect(a.page.getByRole('button', { name: 'Leksakståget' })).toHaveCount(0);
  await host.next('clue');
  await a.handle.click();
  await expect.poll(async () => (await played()).length).toBe(3);

  // Nobody is right, so the reveal gets the sad trombone.
  await a.answer('Budapest');
  await host.page.getByRole('button', { name: 'Avsluta resan nu' }).click();
  await host.next('reveal');
  await expect.poll(async () => (await played()).length).toBe(4);
  const [deep, toy, brake, trombone] = await played();
  expect(brake).toBe(toy);
  expect(new Set([deep, toy, trombone]).size).toBe(3);
});

test('the New Year theme ends journeys with rockets', async ({ night }) => {
  const host = await night.host();
  await host.start('Nyårsresan', [city('Kiruna'), city('Ystad')], { theme: 'new_year' });
  const tv = await night.tv();
  const phone = await night.phone(await pinOf(tv), 'Alfa');
  const show = tv.locator('canvas');
  const lit = () =>
    show.evaluate((canvas: HTMLCanvasElement) =>
      canvas
        .getContext('2d')!
        .getImageData(0, 0, canvas.width, canvas.height)
        .data.some((value) => value > 0),
    );

  for (const [answer, expected] of [
    ['Kiruna', 'trip'],
    ['Malmö', 'fizzle'],
  ]) {
    await host.next('intro');
    await host.next('clue');
    await phone.brakeAndAnswer(answer);
    await host.page.getByRole('button', { name: 'Avsluta resan nu' }).click();
    await host.phase('judging');
    await expect(show).not.toHaveAttribute('data-show'); // it would tell if somebody was right
    await host.next('reveal');
    await expect(show).toHaveAttribute('data-show', expected);
    await expect.poll(lit).toBe(true);
    await host.next('scores');
    await expect(show).not.toHaveAttribute('data-show');
  }

  await host.next('finished');
  await expect(show).toHaveAttribute('data-show', 'finale');
  await expect(tv.getByText('Gott nytt år!')).toBeVisible();
});

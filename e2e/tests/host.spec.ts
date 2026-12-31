import { readFile } from 'node:fs/promises';
import { city, expect, test } from './night';

test('a game made in the editor can be saved, exported, imported and played', async ({ night }) => {
  const host = await night.host();
  const { page } = host;
  await page.getByRole('button', { name: 'Nytt spel' }).click();
  await page.getByLabel('Spelets namn').fill('Hemgjort');
  await page.getByLabel('Tema').selectOption('Nyår');

  await page.getByRole('button', { name: 'Resa', exact: true }).click();
  await page.getByLabel('Rätt svar').fill('Luleå');
  await expect(page.getByLabel('Tid per ledtråd, sekunder')).toHaveValue('120');
  await page.getByLabel('Tid per ledtråd, sekunder').fill('45');
  await page.getByRole('button', { name: 'Spara' }).click();
  await expect(page.getByText('5 saker kvar innan')).toBeVisible();
  for (const [i, field] of (await page.getByLabel('Text', { exact: true }).all()).entries()) {
    await field.fill(`Hemgjord ledtråd ${i + 1}`);
  }

  await page.getByRole('button', { name: 'Musik', exact: true }).click();
  await page.getByLabel('Fråga', { exact: true }).fill('Vilken låt?');
  await page.getByLabel('Rätt svar').fill('Visan');
  const link = page.getByLabel('Spotify-länk till låten');
  await link.fill('https://example.com/inte-spotify');
  await page.getByRole('button', { name: 'Spara' }).click();
  await expect(page.getByRole('alert')).toContainText('Spotify-länken måste gå till en låt');
  await link.fill(`https://open.spotify.com/intl-sv/track/${'b'.repeat(22)}?si=x`);
  await page.getByRole('button', { name: 'Spara' }).click();
  await expect(page.getByText('Spelet är klart att starta')).toBeVisible();

  await page.getByRole('button', { name: 'Lägg till delfråga' }).click();
  await expect(link).toHaveCount(1);
  await page.getByLabel('Fråga', { exact: true }).nth(1).fill('Vem sjunger?');
  await page.getByLabel('Rätt svar').nth(1).fill('Alfa');
  await page.getByRole('button', { name: 'Ta bort delfråga 1' }).click();
  await expect(page.getByLabel('Fråga', { exact: true })).toHaveValue('Vem sjunger?');
  await expect(link).toHaveValue(/b{22}/);
  await page.getByRole('button', { name: 'Spara' }).click();
  await expect(page.getByText('Spelet är klart att starta')).toBeVisible();

  await page.getByRole('link', { name: 'Mina spel' }).click();
  const cards = page.getByRole('listitem').filter({ hasText: 'Hemgjort' });
  const download = page.waitForEvent('download');
  await cards.getByRole('link', { name: 'Exportera' }).click();
  const file = await (await download).path();
  await cards.getByRole('button', { name: 'Ta bort' }).click();
  await expect(cards).toHaveCount(0);

  await page
    .getByLabel('Importera')
    .setInputFiles({ name: 'x.zip', mimeType: 'application/zip', buffer: await readFile(file) });
  await expect(cards).toHaveCount(1);

  await host.startFromList('Hemgjort');
  const tv = await night.tv();
  await expect(tv.locator('main')).toHaveAttribute('data-theme', 'new_year');
  const pin = (await tv.getByTestId('pin').textContent())!.trim();
  await night.phone(pin, 'Alfa');
  await host.next('intro');
  await host.next('clue');
  await expect(tv.getByTestId('clue')).toHaveText('Hemgjord ledtråd 1');
  await expect(tv.getByRole('timer')).toHaveText(/4\d/);
});

test('the sample game is ready to play, with sound on the TV', async ({ night }) => {
  const host = await night.host();
  await host.startFromList('Provresan');
  const tv = await night.tv();
  const pin = (await tv.getByTestId('pin').textContent())!.trim();
  await night.phone(pin, 'Alfa');
  await host.next('intro');
  for (let round = 0; round < 2; round++) {
    await host.page.getByRole('button', { name: 'Hoppa över omgången' }).click();
    await expect(host.page.getByText(`Omgång ${round + 2} av 5`)).toBeVisible();
  }
  await host.next('question');
  await expect
    .poll(() => tv.locator('audio').evaluate((audio: HTMLAudioElement) => audio.currentTime))
    .toBeGreaterThan(0.3);
  await host.page.getByRole('button', { name: 'Stoppa' }).click();
  await expect
    .poll(() => tv.locator('audio').evaluate((audio: HTMLAudioElement) => audio.paused))
    .toBe(true);
});

test('the host corrects scores and the phone address', async ({ night }) => {
  const host = await night.host();
  await host.start('Rättning', [city('Bern')]);
  const tv = await night.tv();
  const pin = (await tv.getByTestId('pin').textContent())!.trim();
  const phone = await night.phone(pin, 'Alfa');
  await host.page.getByRole('button', { name: 'Plus ett poäng till Alfa' }).click();
  await expect(phone.page.getByText('1 poäng')).toBeVisible();

  await host.page.getByRole('button', { name: 'Ändra adressen' }).click();
  await host.page.getByLabel('Adress för telefonerna').fill('192.168.1.20');
  await host.page.getByRole('button', { name: 'Spara adressen' }).click();
  await expect(tv.getByText('192.168.1.20:8000')).toBeVisible();

  await host.page.getByRole('button', { name: 'Ta bort' }).click();
  await expect(phone.page.getByRole('heading', { name: 'Stig ombord' })).toBeVisible();
});

test('the host view is locked without the code', async ({ page }) => {
  await page.goto('/host');
  await page.getByLabel('Värdkod').fill('000000');
  await page.getByRole('button', { name: 'Logga in' }).click();
  await expect(page.getByRole('alert')).toHaveText('Fel värdkod.');
});

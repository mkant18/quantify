// Layout and accessibility basics on a desktop and a phone-sized viewport: no horizontal overflow on any surface (also with
// a review result on screen), keyboard focus that is visibly marked, and live regions for stage progress and status.
import { FIXTURE_TXT, expect, reviewEvents, startReview, test } from './support'

const VIEWPORTS = [
  { label: 'desktop 1440x900', size: { width: 1440, height: 900 } },
  { label: 'mobile 390x844', size: { width: 390, height: 844 } },
] as const

// scrollWidth is the page's content width; anything wider than the viewport is a horizontal scrollbar.
async function horizontalOverflow(page: import('@playwright/test').Page): Promise<number> {
  return page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)
}

for (const vp of VIEWPORTS) {
  test.describe(vp.label, () => {
    test.use({ viewport: vp.size })

    test('no horizontal overflow on any surface, including a review on screen', async ({ page }) => {
      for (const path of ['/', '/corpus', '/corpus?view=graph', '/corpus?view=queue']) {
        await page.goto(path)
        await expect(page.locator('main')).toBeVisible()
        expect(await horizontalOverflow(page), `overflow on ${path}`).toBeLessThanOrEqual(0)
      }

      await page.goto('/')
      await page.getByLabel(/Load \.pdf/).setInputFiles(FIXTURE_TXT)
      await startReview(page)
      await expect(page.getByLabel('Annotated document')).toBeVisible()
      await expect(page.getByLabel('Prioritized findings')).toBeVisible()
      expect(await horizontalOverflow(page), 'overflow with a review on screen').toBeLessThanOrEqual(0)
    })
  })
}

test('focus is visibly marked for keyboard users, and the skip link moves focus into the page', async ({ page }) => {
  await page.goto('/')
  await page.keyboard.press('Tab')
  const skip = page.getByRole('link', { name: 'Skip to content' })
  await expect(skip).toBeFocused()
  expect(await skip.evaluate((el) => el.matches(':focus-visible'))).toBe(true)
  await page.keyboard.press('Enter')
  await expect(page).toHaveURL(/#main-content$/)

  await page.goto('/')
  await page.keyboard.press('Tab')
  await page.keyboard.press('Tab')
  const nav = page.getByRole('link', { name: 'Review Workbench' })
  await expect(nav).toBeFocused()
  // The stylesheet draws a visible ring on :focus-visible; check the computed style, not just the pseudo-class match.
  const ring = await nav.evaluate((el) => {
    const s = getComputedStyle(el)
    return { outline: s.outlineStyle, outlineWidth: s.outlineWidth, shadow: s.boxShadow }
  })
  expect((ring.outline !== 'none' && ring.outlineWidth !== '0px') || ring.shadow !== 'none').toBe(true)
})

test('degraded state and stage progress are announced through live regions', async ({ page }) => {
  await page.goto('/')
  await expect(page.locator('header .degraded-pill')).toHaveAttribute('role', 'status')

  // The stage strip is only mounted once a run starts (see RunInspector), so it is checked from that point on.
  await page.getByLabel(/Load \.pdf/).setInputFiles(FIXTURE_TXT)
  const streamed = startReview(page)
  const stageStrip = page.locator('.stage-strip')
  await expect(stageStrip).toHaveAttribute('role', 'status')
  await expect(stageStrip).toHaveAttribute('aria-live', 'polite')

  const events = await reviewEvents(await streamed)
  expect(events[events.length - 1].event).toBe('complete')
  await expect(stageStrip).toHaveAttribute('aria-busy', 'false')
  await expect(page.locator('.receipt')).toHaveAttribute('aria-expanded', 'false')
})

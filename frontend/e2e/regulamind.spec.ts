import { expect, test } from '@playwright/test'

test('overview loads live document integration', async ({ page, request }) => {
  const health = await request.get('http://127.0.0.1:8000/api/health')
  expect(health.ok()).toBeTruthy()

  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Overview' })).toBeVisible()
  await expect(page.getByText('Document library')).toBeVisible()
  await expect(page.getByText('API Operational')).toBeVisible()
})

test('ask and navigation views render', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Ask', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Source-based answers' })).toBeVisible()

  await page.getByRole('button', { name: 'Compare', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Regulatory comparison' })).toBeVisible()

  await page.getByRole('button', { name: 'Gap analysis', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Compliance gap analysis' })).toBeVisible()

  await page.getByRole('button', { name: 'Audit', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Audit history' })).toBeVisible()
})

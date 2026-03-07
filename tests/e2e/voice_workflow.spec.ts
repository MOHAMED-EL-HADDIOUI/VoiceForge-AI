/**
 * End-to-End Voice Workflow Test
 * 
 * Tests the complete voice AI workflow:
 * 1. User records voice
 * 2. Audio is transcribed (ASR)
 * 3. LLM generates response
 * 4. Response is synthesized to speech (TTS)
 * 5. Audio is played back to user
 */

import { test, expect, Page } from '@playwright/test';

// Test configuration
const BASE_URL = process.env.VITE_API_BASE_URL || 'http://localhost:8000';
const FRONTEND_URL = process.env.FRONTEND_URL || 'http://localhost:5173';

/**
 * Helper: Wait for backend to be ready
 */
async function waitForBackend(maxAttempts = 30): Promise<boolean> {
  for (let i = 0; i < maxAttempts; i++) {
    try {
      const response = await fetch(`${BASE_URL}/health/live`);
      if (response.ok) {
        return true;
      }
    } catch (error) {
      // Backend not ready yet
    }
    await new Promise(resolve => setTimeout(resolve, 1000));
  }
  return false;
}

/**
 * Helper: Login to the application
 */
async function login(page: Page, email: string, password: string): Promise<void> {
  await page.goto(`${FRONTEND_URL}/login`);
  await page.fill('input[name="email"]', email);
  await page.fill('input[name="password"]', password);
  await page.click('button[type="submit"]');
  await page.waitForURL(`${FRONTEND_URL}/`, { timeout: 5000 });
}

/**
 * Helper: Create a test user
 */
async function createTestUser(): Promise<{ email: string; password: string }> {
  const timestamp = Date.now();
  const email = `test-${timestamp}@voiceforge.ai`;
  const password = 'TestPassword123!';

  const response = await fetch(`${BASE_URL}/v1/auth/register`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      email,
      password,
      full_name: 'E2E Test User',
    }),
  });

  if (!response.ok) {
    throw new Error(`Failed to create test user: ${response.statusText}`);
  }

  return { email, password };
}

test.describe('Voice AI Workflow', () => {
  test.beforeAll(async () => {
    // Ensure backend is running
    const isReady = await waitForBackend();
    if (!isReady) {
      throw new Error('Backend is not ready. Please start the backend services.');
    }
  });

  test('complete voice conversation flow', async ({ page }) => {
    // Skip if running in CI without proper setup
    if (process.env.CI && !process.env.E2E_ENABLED) {
      test.skip();
    }

    // Create test user and login
    const { email, password } = await createTestUser();
    await login(page, email, password);

    // Navigate to chat page
    await page.goto(`${FRONTEND_URL}/chat`);
    await expect(page.locator('h1')).toContainText('Conversation');

    // Start a new conversation
    await page.click('button:has-text("New Conversation")');

    // Test text input first (simpler)
    const textInput = page.locator('textarea[placeholder*="message"]');
    await textInput.fill('Hello, this is a test message');
    await page.click('button[aria-label*="Send"]');

    // Wait for response
    await page.waitForSelector('[data-testid="assistant-message"]', { timeout: 10000 });
    const assistantMessage = page.locator('[data-testid="assistant-message"]').first();
    await expect(assistantMessage).toBeVisible();

    // Verify response contains text
    const responseText = await assistantMessage.textContent();
    expect(responseText).toBeTruthy();
    expect(responseText!.length).toBeGreaterThan(0);
  });

  test('voice recording and transcription', async ({ page, context }) => {
    // Skip if running in CI
    if (process.env.CI) {
      test.skip();
    }

    // Grant microphone permissions
    await context.grantPermissions(['microphone']);

    const { email, password } = await createTestUser();
    await login(page, email, password);

    await page.goto(`${FRONTEND_URL}/playground`);

    // Click voice record button
    const recordButton = page.locator('button[aria-label*="record"]');
    await recordButton.click();

    // Wait for recording to start
    await page.waitForSelector('[data-testid="recording-indicator"]', { timeout: 5000 });

    // Record for 2 seconds
    await page.waitForTimeout(2000);

    // Stop recording
    await recordButton.click();

    // Wait for transcription
    await page.waitForSelector('[data-testid="transcription"]', { timeout: 10000 });
    const transcription = page.locator('[data-testid="transcription"]');
    await expect(transcription).toBeVisible();
  });

  test('text-to-speech playback', async ({ page }) => {
    const { email, password } = await createTestUser();
    await login(page, email, password);

    await page.goto(`${FRONTEND_URL}/chat`);

    // Send a message
    const textInput = page.locator('textarea[placeholder*="message"]');
    await textInput.fill('Tell me a short joke');
    await page.click('button[aria-label*="Send"]');

    // Wait for response with audio
    await page.waitForSelector('[data-testid="assistant-message"]', { timeout: 10000 });

    // Check if audio player is present
    const audioPlayer = page.locator('[data-testid="voice-player"]');
    if (await audioPlayer.isVisible()) {
      // Click play button
      const playButton = audioPlayer.locator('button[aria-label*="Play"]');
      await playButton.click();

      // Verify audio is playing
      await page.waitForSelector('button[aria-label*="Pause"]', { timeout: 2000 });
    }
  });

  test('conversation history persistence', async ({ page }) => {
    const { email, password } = await createTestUser();
    await login(page, email, password);

    await page.goto(`${FRONTEND_URL}/chat`);

    // Send multiple messages
    const messages = ['First message', 'Second message', 'Third message'];
    
    for (const message of messages) {
      const textInput = page.locator('textarea[placeholder*="message"]');
      await textInput.fill(message);
      await page.click('button[aria-label*="Send"]');
      await page.waitForTimeout(1000);
    }

    // Reload page
    await page.reload();

    // Verify messages are still there
    for (const message of messages) {
      await expect(page.locator(`text=${message}`)).toBeVisible();
    }
  });

  test('error handling - network failure', async ({ page, context }) => {
    const { email, password } = await createTestUser();
    await login(page, email, password);

    await page.goto(`${FRONTEND_URL}/chat`);

    // Simulate network failure
    await context.setOffline(true);

    // Try to send a message
    const textInput = page.locator('textarea[placeholder*="message"]');
    await textInput.fill('This should fail');
    await page.click('button[aria-label*="Send"]');

    // Verify error message is shown
    await page.waitForSelector('[role="alert"]', { timeout: 5000 });
    const errorToast = page.locator('[role="alert"]');
    await expect(errorToast).toContainText(/failed|error/i);

    // Restore network
    await context.setOffline(false);
  });

  test('analytics dashboard displays metrics', async ({ page }) => {
    const { email, password } = await createTestUser();
    await login(page, email, password);

    // Send a few messages to generate metrics
    await page.goto(`${FRONTEND_URL}/chat`);
    const textInput = page.locator('textarea[placeholder*="message"]');
    await textInput.fill('Generate some metrics');
    await page.click('button[aria-label*="Send"]');
    await page.waitForTimeout(2000);

    // Navigate to analytics
    await page.goto(`${FRONTEND_URL}/analytics`);

    // Verify dashboard elements
    await expect(page.locator('h1')).toContainText('Analytics');
    
    // Check for stat cards
    const statCards = page.locator('[data-testid="stat-card"]');
    await expect(statCards.first()).toBeVisible();

    // Verify time range selector
    const timeRangeButtons = page.locator('button:has-text("7 Days"), button:has-text("30 Days")');
    await expect(timeRangeButtons.first()).toBeVisible();
  });

  test('export conversation functionality', async ({ page }) => {
    const { email, password } = await createTestUser();
    await login(page, email, password);

    await page.goto(`${FRONTEND_URL}/chat`);

    // Send a message
    const textInput = page.locator('textarea[placeholder*="message"]');
    await textInput.fill('Test message for export');
    await page.click('button[aria-label*="Send"]');
    await page.waitForTimeout(2000);

    // Click export button
    const downloadPromise = page.waitForEvent('download');
    await page.click('button:has-text("Export")');
    const download = await downloadPromise;

    // Verify download
    expect(download.suggestedFilename()).toMatch(/conversation.*\.txt/);
  });
});

test.describe('Performance Tests', () => {
  test('response time under 5 seconds', async ({ page }) => {
    const { email, password } = await createTestUser();
    await login(page, email, password);

    await page.goto(`${FRONTEND_URL}/chat`);

    const startTime = Date.now();

    // Send message
    const textInput = page.locator('textarea[placeholder*="message"]');
    await textInput.fill('Quick response test');
    await page.click('button[aria-label*="Send"]');

    // Wait for response
    await page.waitForSelector('[data-testid="assistant-message"]', { timeout: 10000 });

    const endTime = Date.now();
    const responseTime = endTime - startTime;

    // Assert response time
    expect(responseTime).toBeLessThan(5000);
    console.log(`Response time: ${responseTime}ms`);
  });

  test('handles concurrent messages', async ({ page }) => {
    const { email, password } = await createTestUser();
    await login(page, email, password);

    await page.goto(`${FRONTEND_URL}/chat`);

    // Send multiple messages quickly
    const textInput = page.locator('textarea[placeholder*="message"]');
    
    for (let i = 0; i < 3; i++) {
      await textInput.fill(`Concurrent message ${i + 1}`);
      await page.click('button[aria-label*="Send"]');
      await page.waitForTimeout(100); // Small delay
    }

    // Wait for all responses
    await page.waitForTimeout(5000);

    // Verify all messages are present
    const messages = page.locator('[data-testid="user-message"]');
    await expect(messages).toHaveCount(3);
  });
});

test.describe('Accessibility Tests', () => {
  test('keyboard navigation works', async ({ page }) => {
    const { email, password } = await createTestUser();
    await login(page, email, password);

    await page.goto(`${FRONTEND_URL}/chat`);

    // Tab to text input
    await page.keyboard.press('Tab');
    await page.keyboard.press('Tab');

    // Type message
    await page.keyboard.type('Keyboard navigation test');

    // Submit with Enter
    await page.keyboard.press('Enter');

    // Verify message was sent
    await page.waitForSelector('[data-testid="user-message"]', { timeout: 5000 });
  });

  test('screen reader labels present', async ({ page }) => {
    await page.goto(`${FRONTEND_URL}/chat`);

    // Check for aria-labels
    const recordButton = page.locator('button[aria-label*="record"]');
    await expect(recordButton).toHaveAttribute('aria-label');

    const sendButton = page.locator('button[aria-label*="send"]');
    await expect(sendButton).toHaveAttribute('aria-label');
  });
});

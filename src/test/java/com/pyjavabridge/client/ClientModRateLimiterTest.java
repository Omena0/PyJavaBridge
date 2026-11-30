package com.pyjavabridge.client;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ClientModRateLimiterTest {

    @Test
    void limitsFrameCountPerWindow() {
        ClientModRateLimiter limiter = new ClientModRateLimiter();
        long now = 1_000_000_000L;
        assertTrue(limiter.allow(1, 2, 1_000_000, now));
        assertTrue(limiter.allow(1, 2, 1_000_000, now));
        assertFalse(limiter.allow(1, 2, 1_000_000, now));
        assertTrue(limiter.allow(1, 2, 1_000_000, now + 1_000_000_000L));
    }

    @Test
    void limitsBytesPerWindow() {
        ClientModRateLimiter limiter = new ClientModRateLimiter();
        long now = 5_000_000_000L;
        assertTrue(limiter.allow(60, 100, 100, now));
        assertFalse(limiter.allow(50, 100, 100, now));
        assertTrue(limiter.allow(40, 100, 100, now));
    }

    @Test
    void counterResetRestartsWindow() {
        ClientModRateLimiter limiter = new ClientModRateLimiter();
        long now = 42L;
        assertTrue(limiter.allow(10, 1, 1000, now));
        assertFalse(limiter.allow(10, 1, 1000, now));
        limiter.reset();
        assertTrue(limiter.allow(10, 1, 1000, now));
    }

    @Test
    void clockGoingBackwardsStartsFreshWindow() {
        ClientModRateLimiter limiter = new ClientModRateLimiter();
        assertTrue(limiter.allow(10, 1, 1000, 10_000_000_000L));
        assertTrue(limiter.allow(10, 1, 1000, 1L));
    }

    @Test
    void negativeFrameSizeIsRejected() {
        ClientModRateLimiter limiter = new ClientModRateLimiter();
        assertFalse(limiter.allow(-1, 10, 1000, 1L));
    }
}

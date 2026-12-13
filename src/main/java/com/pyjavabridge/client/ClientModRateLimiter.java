package com.pyjavabridge.client;

/**
 * Per-player incoming TCP frame and byte rate limiter.
 *
 * <p>A simple one-second sliding window bounds both frame count and byte
 * volume. It is intentionally cheap and independent per session so one
 * misbehaving client cannot consume another player's allowance.</p>
 */
public final class ClientModRateLimiter {
    private static final long WINDOW_NANOS = 1_000_000_000L;

    private long windowStartNanos;
    private int frames;
    private long bytes;

    /**
     * @return true when the frame is within both limits and is counted.
     */
    public synchronized boolean allow(int frameBytes, int maxFrames, long maxBytes, long nowNanos) {
        if (frameBytes < 0) {
            return false;
        }
        if (nowNanos - windowStartNanos >= WINDOW_NANOS || nowNanos < windowStartNanos) {
            windowStartNanos = nowNanos;
            frames = 0;
            bytes = 0;
        }
        if (frames + 1 > maxFrames) {
            return false;
        }
        if (bytes + frameBytes > maxBytes) {
            return false;
        }
        frames++;
        bytes += frameBytes;
        return true;
    }

    public synchronized void reset() {
        windowStartNanos = 0;
        frames = 0;
        bytes = 0;
    }
}

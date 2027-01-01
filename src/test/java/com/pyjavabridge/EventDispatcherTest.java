package com.pyjavabridge;

import org.junit.jupiter.api.Test;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class EventDispatcherTest {
    @Test
    void zeroTimeoutDoesNotWaitForAnIncompleteHandler() throws InterruptedException {
        CountDownLatch handler = new CountDownLatch(1);

        assertFalse(EventDispatcher.awaitCompletion(handler, 0, () -> { }));
        assertEquals(1, handler.getCount());
        handler.countDown();
        assertEquals(0, handler.getCount());
    }

    @Test
    void noTimeoutWaitsUntilTheHandlerCompletesAndKeepsPumpingMainThreadWork() throws InterruptedException {
        CountDownLatch handler = new CountDownLatch(1);
        AtomicInteger pumpCalls = new AtomicInteger();
        Thread completion = new Thread(() -> {
            try {
                Thread.sleep(20);
            } catch (InterruptedException exception) {
                Thread.currentThread().interrupt();
                return;
            }
            handler.countDown();
        });
        completion.start();

        assertTrue(EventDispatcher.awaitCompletion(handler, -1, pumpCalls::incrementAndGet));
        completion.join();
        assertTrue(pumpCalls.get() > 0);
    }
}

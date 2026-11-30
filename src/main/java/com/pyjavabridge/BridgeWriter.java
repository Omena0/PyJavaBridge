package com.pyjavabridge;

import java.io.BufferedOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.ReentrantLock;
import java.util.function.Consumer;

/**
 * Bounded, ordered writer for the Python bridge pipe.
 *
 * <p>Producers never write to the OS pipe directly. A single daemon writer
 * thread drains a bounded queue, so a Python process that stops reading cannot
 * block the Bukkit main thread. Both message count and byte capacity are
 * bounded.</p>
 *
 * <p>Overflow policy:</p>
 * <ul>
 *   <li>Critical protocol frames (calls, responses, errors, shutdown) wait for
 *       capacity only up to the caller-supplied deadline. If capacity is still
 *       unavailable the writer is failed loudly and pending work is aborted.</li>
 *   <li>Non-critical event notifications are dropped when the queue is full.</li>
 * </ul>
 */
final class BridgeWriter {
    interface FailureListener {
        void onWriterFailure(Throwable cause);
    }

    private static final byte[] POISON = new byte[0];

    private final OutputStream rawOutput;
    private final int maxMessages;
    private final long maxBytes;
    private final FailureListener failureListener;
    private final String name;

    private final ReentrantLock lock = new ReentrantLock();
    private final Condition notEmpty = lock.newCondition();
    private final Condition notFull = lock.newCondition();
    private final Deque<byte[]> queue = new ArrayDeque<>();
    private final AtomicBoolean failed = new AtomicBoolean(false);
    private final AtomicBoolean closed = new AtomicBoolean(false);
    private final AtomicLong droppedNotifications = new AtomicLong();

    private long queuedBytes;
    private boolean draining = true;
    private Throwable failure;
    private Thread thread;
    private volatile boolean flushRequested;

    BridgeWriter(String name, OutputStream output, int maxMessages, long maxBytes,
            FailureListener failureListener) {
        this.name = name;
        this.rawOutput = output;
        this.maxMessages = Math.max(1, maxMessages);
        this.maxBytes = Math.max(1024, maxBytes);
        this.failureListener = failureListener;
    }

    void start() {
        thread = new Thread(this::run, "PyJavaBridge-Writer-" + name);
        thread.setDaemon(true);
        thread.start();
    }

    boolean isFailed() {
        return failed.get();
    }

    Throwable failureCause() {
        return failure;
    }

    long droppedNotifications() {
        return droppedNotifications.get();
    }

    int queuedMessages() {
        lock.lock();
        try {
            return queue.size();
        } finally {
            lock.unlock();
        }
    }

    long queuedBytes() {
        lock.lock();
        try {
            return queuedBytes;
        } finally {
            lock.unlock();
        }
    }

    /**
     * Enqueue one framed payload.
     *
     * @param payload  serialized message bytes (without the 4-byte length)
     * @param critical whether the frame may be dropped under pressure
     * @param waitMs   maximum time to wait for capacity (ignored when non-critical)
     * @return true when enqueued, false when a non-critical frame was dropped
     */
    boolean submit(byte[] payload, boolean critical, long waitMs) throws IOException {
        if (payload == null) {
            return false;
        }
        if (payload.length > maxBytes) {
            throw new IOException("Bridge message exceeds write queue byte capacity");
        }
        if (failed.get() || closed.get()) {
            throw new IOException("Bridge writer is closed");
        }

        long deadline = System.nanoTime() + Math.max(0L, waitMs) * 1_000_000L;
        lock.lock();
        try {
            while (queue.size() >= maxMessages || queuedBytes + payload.length > maxBytes) {
                if (failed.get() || closed.get()) {
                    throw new IOException("Bridge writer is closed");
                }
                if (!critical) {
                    droppedNotifications.incrementAndGet();
                    return false;
                }
                long remaining = deadline - System.nanoTime();
                if (remaining <= 0L) {
                    IOException overflow = new IOException(
                            "Bridge write queue saturated (" + queue.size() + " messages, "
                                    + queuedBytes + " bytes)");
                    failLocked(overflow);
                    throw overflow;
                }
                try {
                    notFull.awaitNanos(remaining);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IOException("Interrupted waiting for bridge write capacity", e);
                }
            }
            if (failed.get() || closed.get()) {
                throw new IOException("Bridge writer is closed");
            }
            queue.addLast(payload);
            queuedBytes += payload.length;
            notEmpty.signal();
            return true;
        } finally {
            lock.unlock();
        }
    }

    /**
     * Enqueue a batch atomically with respect to capacity. Either every frame
     * is queued or none is.
     */
    boolean submitAll(List<byte[]> payloads, boolean critical, long waitMs) throws IOException {
        if (payloads == null || payloads.isEmpty()) {
            return true;
        }
        long totalBytes = 0L;
        for (byte[] payload : payloads) {
            if (payload == null || payload.length > maxBytes) {
                throw new IOException("Bridge batch contains an invalid/oversized frame");
            }
            totalBytes += payload.length;
        }
        if (failed.get() || closed.get()) {
            throw new IOException("Bridge writer is closed");
        }

        long deadline = System.nanoTime() + Math.max(0L, waitMs) * 1_000_000L;
        lock.lock();
        try {
            while (queue.size() + payloads.size() > maxMessages
                    || queuedBytes + totalBytes > maxBytes) {
                if (failed.get() || closed.get()) {
                    throw new IOException("Bridge writer is closed");
                }
                if (!critical) {
                    droppedNotifications.incrementAndGet();
                    return false;
                }
                long remaining = deadline - System.nanoTime();
                if (remaining <= 0L) {
                    IOException overflow = new IOException(
                            "Bridge write queue saturated while enqueueing batch");
                    failLocked(overflow);
                    throw overflow;
                }
                try {
                    notFull.awaitNanos(remaining);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IOException("Interrupted waiting for bridge write capacity", e);
                }
            }
            if (failed.get() || closed.get()) {
                throw new IOException("Bridge writer is closed");
            }
            for (byte[] payload : payloads) {
                queue.addLast(payload);
                queuedBytes += payload.length;
            }
            notEmpty.signalAll();
            return true;
        } finally {
            lock.unlock();
        }
    }

    private void run() {
        DataOutputStream out = new DataOutputStream(new BufferedOutputStream(rawOutput, 64 * 1024));
        try {
            while (true) {
                byte[] frame;
                lock.lock();
                try {
                    while (queue.isEmpty() && draining && !failed.get()) {
                        try {
                            notEmpty.await();
                        } catch (InterruptedException e) {
                            Thread.currentThread().interrupt();
                            return;
                        }
                    }
                    if (failed.get()) {
                        return;
                    }
                    if (queue.isEmpty() && !draining) {
                        return;
                    }
                    frame = queue.pollFirst();
                    if (frame != null) {
                        queuedBytes -= frame.length;
                        notFull.signalAll();
                    }
                } finally {
                    lock.unlock();
                }

                if (frame == null || frame == POISON) {
                    continue;
                }

                out.writeInt(frame.length);
                out.write(frame);
                lock.lock();
                try {
                    if (queue.isEmpty()) {
                        flushRequested = true;
                    }
                } finally {
                    lock.unlock();
                }
                if (flushRequested) {
                    flushRequested = false;
                    out.flush();
                }
            }
        } catch (Throwable t) {
            fail(t);
        } finally {
            try {
                out.flush();
            } catch (Throwable ignored) {
            }
            try {
                out.close();
            } catch (Throwable ignored) {
            }
        }
    }

    /** Close after a bounded attempt to flush queued frames. Never blocks beyond timeout. */
    void close(long timeoutMs) {
        if (!closed.compareAndSet(false, true)) {
            awaitWriter(Math.min(Math.max(timeoutMs, 0L), 1000L));
            return;
        }
        lock.lock();
        try {
            draining = false;
            notEmpty.signalAll();
            notFull.signalAll();
        } finally {
            lock.unlock();
        }
        awaitWriter(timeoutMs);
        if (thread != null && thread.isAlive()) {
            // Output is blocked; abort the writer rather than letting shutdown hang.
            fail(new IOException("Bridge writer did not drain within shutdown deadline"));
            try {
                rawOutput.close();
            } catch (Throwable ignored) {
            }
            thread.interrupt();
            awaitWriter(200L);
        }
    }

    /** Abort immediately without draining. */
    void abort(Throwable cause) {
        fail(cause == null ? new IOException("Bridge writer aborted") : cause);
        try {
            rawOutput.close();
        } catch (Throwable ignored) {
        }
        if (thread != null) {
            thread.interrupt();
        }
    }

    private void awaitWriter(long timeoutMs) {
        if (thread == null || thread == Thread.currentThread()) {
            return;
        }
        try {
            thread.join(Math.max(0L, timeoutMs));
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    private void fail(Throwable cause) {
        lock.lock();
        try {
            failLocked(cause);
        } finally {
            lock.unlock();
        }
    }

    private void failLocked(Throwable cause) {
        if (!failed.compareAndSet(false, true)) {
            return;
        }
        failure = cause;
        queue.clear();
        queuedBytes = 0L;
        notFull.signalAll();
        notEmpty.signalAll();
        if (failureListener != null) {
            // Invoked on the writer/producer thread; listeners must offload.
            Thread dispatcher = new Thread(() -> failureListener.onWriterFailure(cause),
                    "PyJavaBridge-WriterFailure-" + name);
            dispatcher.setDaemon(true);
            dispatcher.start();
        }
    }

    static long defaultWaitMs(boolean primaryThread) {
        return primaryThread ? 0L : TimeUnit.MILLISECONDS.toMillis(100);
    }
}

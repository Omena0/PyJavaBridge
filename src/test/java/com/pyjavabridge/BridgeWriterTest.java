package com.pyjavabridge;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

class BridgeWriterTest {

    private static byte[] frame(String text) {
        return text.getBytes(java.nio.charset.StandardCharsets.UTF_8);
    }

    @Test
    void slowReaderDoesNotBlockProducer() throws Exception {
        BlockingOutputStream sink = new BlockingOutputStream();
        BridgeWriter writer = new BridgeWriter("test", sink, 8, 1_000_000, cause -> { });
        writer.start();
        try {
            writer.submit(frame("first"), 0);
            assertTrue(sink.writeStarted.await(2, TimeUnit.SECONDS), "writer should reach the pipe");

            long start = System.nanoTime();
            writer.submit(frame("second"), 0);
            writer.submit(frame("third"), 0);
            long elapsedMs = (System.nanoTime() - start) / 1_000_000L;
            assertTrue(elapsedMs < 200, "enqueue must not wait for the OS pipe; took " + elapsedMs + "ms");
        } finally {
            sink.release();
            writer.close(1000);
        }
    }

    @Test
    void saturatedQueueFailsRatherThanDroppingFrames() throws Exception {
        BlockingOutputStream sink = new BlockingOutputStream();
        BridgeWriter writer = new BridgeWriter("test", sink, 3, 1_000_000, cause -> { });
        writer.start();
        try {
            writer.submit(frame("in-flight"), 0);
            assertTrue(sink.writeStarted.await(2, TimeUnit.SECONDS));
            for (int i = 0; i < 3; i++) {
                writer.submit(frame("queued-" + i), 0);
            }

            long start = System.nanoTime();
            assertThrows(IOException.class, () -> writer.submit(frame("overflow"), 0));
            long elapsedMs = (System.nanoTime() - start) / 1_000_000L;
            assertTrue(elapsedMs < 500, "main-thread overflow must fail fast; took " + elapsedMs + "ms");
            assertTrue(writer.isFailed());
        } finally {
            sink.release();
            writer.close(1000);
        }
    }

    @Test
    void preservesSubmissionOrder() throws Exception {
        CapturingOutputStream sink = new CapturingOutputStream();
        BridgeWriter writer = new BridgeWriter("test", sink, 4096, 4_000_000, cause -> { });
        writer.start();
        for (int i = 0; i < 300; i++) {
            writer.submit(frame("message-" + i), 100);
        }
        writer.close(3000);

        List<String> received = sink.frames();
        assertEquals(300, received.size());
        for (int i = 0; i < 300; i++) {
            assertEquals("message-" + i, received.get(i));
        }
    }

    @Test
    void concurrentProducersPreservePerProducerOrder() throws Exception {
        CapturingOutputStream sink = new CapturingOutputStream();
        BridgeWriter writer = new BridgeWriter("test", sink, 8192, 8_000_000, cause -> { });
        writer.start();
        ExecutorService pool = Executors.newFixedThreadPool(4);
        CountDownLatch start = new CountDownLatch(1);
        for (int producer = 0; producer < 4; producer++) {
            final int id = producer;
            pool.submit(() -> {
                start.await();
                for (int i = 0; i < 100; i++) {
                    writer.submit(frame(id + ":" + i), 200);
                }
                return null;
            });
        }
        start.countDown();
        pool.shutdown();
        assertTrue(pool.awaitTermination(10, TimeUnit.SECONDS));
        writer.close(5000);

        int[] next = new int[4];
        for (String text : sink.frames()) {
            String[] parts = text.split(":");
            int producer = Integer.parseInt(parts[0]);
            int seq = Integer.parseInt(parts[1]);
            assertEquals(next[producer], seq, "per-producer ordering broken");
            next[producer]++;
        }
        for (int i = 0; i < 4; i++) {
            assertEquals(100, next[i]);
        }
    }

    @Test
    void writerFailureIsReportedAndFutureSubmitsFail() throws Exception {
        OutputStream failing = new OutputStream() {
            @Override
            public void write(int b) throws IOException {
                throw new IOException("broken pipe");
            }

            @Override
            public void write(byte[] b, int off, int len) throws IOException {
                throw new IOException("broken pipe");
            }
        };
        CountDownLatch notified = new CountDownLatch(1);
        AtomicReference<Throwable> cause = new AtomicReference<>();
        BridgeWriter writer = new BridgeWriter("test", failing, 8, 1_000_000, error -> {
            cause.set(error);
            notified.countDown();
        });
        writer.start();
        writer.submit(frame("boom"), 0);
        assertTrue(notified.await(3, TimeUnit.SECONDS), "failure listener should run");
        assertTrue(writer.isFailed());
        assertTrue(cause.get() instanceof IOException);
        assertThrows(IOException.class, () -> writer.submit(frame("later"), 0));
    }

    @Test
    void closeIsBoundedWhenReaderIsStuck() throws Exception {
        BlockingOutputStream sink = new BlockingOutputStream();
        BridgeWriter writer = new BridgeWriter("test", sink, 8, 1_000_000, cause -> { });
        writer.start();
        writer.submit(frame("blocked"), 0);
        assertTrue(sink.writeStarted.await(2, TimeUnit.SECONDS));

        long start = System.nanoTime();
        writer.close(100);
        long elapsedMs = (System.nanoTime() - start) / 1_000_000L;
        assertTrue(elapsedMs < 1500, "close must be bounded; took " + elapsedMs + "ms");
    }

    /** OutputStream whose writes block until released. */
    private static final class BlockingOutputStream extends OutputStream {
        final CountDownLatch writeStarted = new CountDownLatch(1);
        private final CountDownLatch release = new CountDownLatch(1);
        private final CountDownLatch closed = new CountDownLatch(1);

        void release() {
            release.countDown();
        }

        @Override
        public void write(int b) throws IOException {
            write(new byte[]{(byte) b}, 0, 1);
        }

        @Override
        public void write(byte[] b, int off, int len) throws IOException {
            writeStarted.countDown();
            try {
                while (true) {
                    if (release.await(20, TimeUnit.MILLISECONDS)) {
                        return;
                    }
                    if (closed.getCount() == 0) {
                        throw new IOException("stream closed while blocked");
                    }
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IOException("interrupted", e);
            }
        }

        @Override
        public void close() {
            closed.countDown();
            release.countDown();
        }
    }

    /** OutputStream that records complete 4-byte-length-prefixed frames. */
    private static final class CapturingOutputStream extends OutputStream {
        private final ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        private final Object lock = new Object();

        @Override
        public synchronized void write(int b) {
            buffer.write(b);
        }

        @Override
        public synchronized void write(byte[] b, int off, int len) {
            buffer.write(b, off, len);
        }

        List<String> frames() {
            synchronized (lock) {
                byte[] bytes = buffer.toByteArray();
                List<String> result = new ArrayList<>();
                int offset = 0;
                while (offset + 4 <= bytes.length) {
                    int length = ByteBuffer.wrap(bytes, offset, 4).getInt();
                    offset += 4;
                    result.add(new String(bytes, offset, length, java.nio.charset.StandardCharsets.UTF_8));
                    offset += length;
                }
                return result;
            }
        }
    }
}

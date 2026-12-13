package com.pyjavabridge.client;

import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.SocketTimeoutException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Map;

/**
 * Length-prefixed MessagePack framing for the proto-v2 TCP transport.
 *
 * <pre>
 * uint16 magic | uint8 tcpVersion | uint8 type | uint16 flags | int32 requestId | int32 bodyLength | body
 * </pre>
 */
public final class ClientModTcpCodec {
    public static final int HEADER_BYTES = 14;
    public static final int MIN_FRAME_BYTES = HEADER_BYTES;
    public static final int MAX_FRAME_BYTES = HEADER_BYTES + ClientModProtocol.MAX_BODY_BYTES;

    private ClientModTcpCodec() {
    }

    public record Decoded(int tcpVersion, int packetType, int flags, int requestId, Map<String, Object> body) {
    }

    public static byte[] encode(int packetType, int flags, int requestId, Map<String, Object> body) throws IOException {
        byte[] bodyBytes = ClientModFrameCodec.encodeBody(body == null ? Map.of() : body);
        ByteBuffer buffer = ByteBuffer.allocate(HEADER_BYTES + bodyBytes.length).order(ByteOrder.BIG_ENDIAN);
        buffer.putShort((short) ClientModProtocol.MAGIC);
        buffer.put((byte) ClientModProtocol.TCP_PROTOCOL_VERSION);
        buffer.put((byte) packetType);
        buffer.putShort((short) flags);
        buffer.putInt(requestId);
        buffer.putInt(bodyBytes.length);
        buffer.put(bodyBytes);
        return buffer.array();
    }

    public static Decoded decode(byte[] frame) throws IOException {
        if (frame == null || frame.length < MIN_FRAME_BYTES) {
            throw new IOException("Frame too short");
        }
        if (frame.length > MAX_FRAME_BYTES) {
            throw new IOException("Frame too large");
        }
        ByteBuffer buffer = ByteBuffer.wrap(frame).order(ByteOrder.BIG_ENDIAN);
        int magic = buffer.getShort() & 0xFFFF;
        if (magic != ClientModProtocol.MAGIC) {
            throw new IOException("Invalid frame magic");
        }
        int version = buffer.get() & 0xFF;
        if (version != ClientModProtocol.TCP_PROTOCOL_VERSION) {
            throw new IOException("Unsupported TCP protocol version: " + version);
        }
        int packetType = buffer.get() & 0xFF;
        int flags = buffer.getShort() & 0xFFFF;
        int requestId = buffer.getInt();
        int bodyLength = buffer.getInt();
        if (bodyLength < 0 || bodyLength > ClientModProtocol.MAX_BODY_BYTES || buffer.remaining() != bodyLength) {
            throw new IOException("Invalid frame body length");
        }
        byte[] body = new byte[bodyLength];
        buffer.get(body);
        return new Decoded(version, packetType, flags, requestId, ClientModFrameCodec.decodeBody(body));
    }

    /** Read exactly one full frame. Returns null on a clean EOF before the first byte. */
    public static byte[] readFrame(InputStream in) throws IOException {
        return readFrame(in, MAX_FRAME_BYTES);
    }

    /** Read one frame while enforcing a configured total-frame byte limit. */
    public static byte[] readFrame(InputStream in, int maxFrameBytes) throws IOException {
        if (maxFrameBytes < HEADER_BYTES) {
            throw new IllegalArgumentException("maxFrameBytes must be at least " + HEADER_BYTES);
        }
        try {
            byte[] header = in.readNBytes(HEADER_BYTES);
            if (header.length == 0) {
                return null;
            }
            if (header.length != HEADER_BYTES) {
                throw new EOFException("Truncated frame header");
            }
            int bodyLength = ByteBuffer.wrap(header, 10, 4).order(ByteOrder.BIG_ENDIAN).getInt();
            if (bodyLength < 0 || bodyLength > ClientModProtocol.MAX_BODY_BYTES
                    || bodyLength > maxFrameBytes - HEADER_BYTES) {
                throw new IOException("Invalid frame body length: " + bodyLength);
            }
            byte[] body = in.readNBytes(bodyLength);
            if (body.length != bodyLength) {
                throw new EOFException("Truncated frame body");
            }
            byte[] frame = new byte[HEADER_BYTES + bodyLength];
            System.arraycopy(header, 0, frame, 0, HEADER_BYTES);
            System.arraycopy(body, 0, frame, HEADER_BYTES, bodyLength);
            return frame;
        } catch (SocketTimeoutException timeout) {
            throw timeout;
        }
    }

    public static void writeFrame(OutputStream out, byte[] frame) throws IOException {
        if (frame == null || frame.length == 0) {
            return;
        }
        synchronized (out) {
            out.write(frame);
            out.flush();
        }
    }
}

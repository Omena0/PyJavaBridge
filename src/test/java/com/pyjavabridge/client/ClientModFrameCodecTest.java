package com.pyjavabridge.client;

import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.*;

/**
 * Unit tests for the client-mod wire frame codec (Java transport layer).
 * Pure Java + MessagePack; no server or Minecraft required.
 */
class ClientModFrameCodecTest {

    @Test
    void roundTripScalars() throws Exception {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("s", "hello");
        body.put("i", 42);
        body.put("l", 9_000_000_000L);
        body.put("d", 3.5);
        body.put("b", true);
        body.put("n", null);

        byte[] frame = ClientModFrameCodec.encodeFrame(ClientModProtocol.CUSTOM_DATA, 0, 7, body);
        ClientModFrameCodec.Frame f = ClientModFrameCodec.decodeFrame(frame);

        assertEquals(ClientModProtocol.PROTOCOL_VERSION, f.protocolVersion());
        assertEquals(ClientModProtocol.CUSTOM_DATA, f.packetType());
        assertEquals(0, f.flags());
        assertEquals(7, f.requestId());
        assertEquals("hello", f.body().get("s"));
        assertEquals(42, ((Number) f.body().get("i")).intValue());
        assertEquals(9_000_000_000L, ((Number) f.body().get("l")).longValue());
        assertEquals(3.5, ((Number) f.body().get("d")).doubleValue(), 1e-9);
        assertEquals(Boolean.TRUE, f.body().get("b"));
        assertTrue(f.body().containsKey("n"));
        assertNull(f.body().get("n"));
    }

    @Test
    void roundTripNestedAndUnicode() throws Exception {
        Map<String, Object> nested = new LinkedHashMap<>();
        nested.put("k", "v");
        List<Object> list = new ArrayList<>();
        list.add(1);
        list.add("two");
        mapBodyRoundTrip(Map.of("nested", nested, "list", list, "emoji", "\uD83D\uDE00\u00e9"));
    }

    private void mapBodyRoundTrip(Map<String, Object> body) throws Exception {
        byte[] frame = ClientModFrameCodec.encodeFrame(ClientModProtocol.COMMAND_REQUEST, 0, 1, body);
        ClientModFrameCodec.Frame f = ClientModFrameCodec.decodeFrame(frame);
        assertEquals(body.get("emoji"), f.body().get("emoji"));
        assertTrue(f.body().containsKey("nested"));
        assertTrue(f.body().containsKey("list"));
    }

    @Test
    void nullBodyBecomesEmptyMap() throws Exception {
        byte[] frame = ClientModFrameCodec.encodeFrame(ClientModProtocol.HEARTBEAT, 0, 0, null);
        ClientModFrameCodec.Frame f = ClientModFrameCodec.decodeFrame(frame);
        assertNotNull(f.body());
        assertTrue(f.body().isEmpty());
    }

    @Test
    void unsignedFlagsAndPacketType() throws Exception {
        byte[] frame = ClientModFrameCodec.encodeFrame(200, 0xFFFF, 5, Map.of());
        ClientModFrameCodec.Frame f = ClientModFrameCodec.decodeFrame(frame);
        assertEquals(200, f.packetType());
        assertEquals(0xFFFF, f.flags());
    }

    @Test
    void negativeRequestIdRoundTrips() throws Exception {
        byte[] frame = ClientModFrameCodec.encodeFrame(ClientModProtocol.ERROR, 0, -1, Map.of());
        assertEquals(-1, ClientModFrameCodec.decodeFrame(frame).requestId());
    }

    @Test
    void rejectsTooShort() {
        IOException e = assertThrows(IOException.class, () -> ClientModFrameCodec.decodeFrame(new byte[5]));
        assertTrue(e.getMessage().toLowerCase().contains("short"));
    }

    @Test
    void rejectsBadMagic() throws Exception {
        byte[] frame = ClientModFrameCodec.encodeFrame(ClientModProtocol.HELLO, 0, 0, Map.of());
        frame[0] = 0x00;
        frame[1] = 0x00;
        IOException e = assertThrows(IOException.class, () -> ClientModFrameCodec.decodeFrame(frame));
        assertTrue(e.getMessage().toLowerCase().contains("magic"));
    }

    @Test
    void rejectsBadVersion() throws Exception {
        byte[] frame = ClientModFrameCodec.encodeFrame(ClientModProtocol.HELLO, 0, 0, Map.of());
        frame[2] = (byte) (ClientModProtocol.PROTOCOL_VERSION + 1);
        IOException e = assertThrows(IOException.class, () -> ClientModFrameCodec.decodeFrame(frame));
        assertTrue(e.getMessage().toLowerCase().contains("version"));
    }

    @Test
    void rejectsOversizedBodyLength() throws Exception {
        byte[] frame = ClientModFrameCodec.encodeFrame(ClientModProtocol.HELLO, 0, 0, Map.of());
        // bodyLen field is the last 4 bytes of the 14-byte header (offset 10..13)
        ByteBuffer bb = ByteBuffer.wrap(frame).order(ByteOrder.BIG_ENDIAN);
        bb.putInt(10, ClientModProtocol.MAX_BODY_BYTES + 1);
        IOException e = assertThrows(IOException.class, () -> ClientModFrameCodec.decodeFrame(frame));
        assertTrue(e.getMessage().toLowerCase().contains("body length") || e.getMessage().toLowerCase().contains("invalid"));
    }

    @Test
    void rejectsTruncatedBody() throws Exception {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("a", "x".repeat(64));
        byte[] frame = ClientModFrameCodec.encodeFrame(ClientModProtocol.CUSTOM_DATA, 0, 0, body);
        byte[] truncated = java.util.Arrays.copyOf(frame, frame.length - 10);
        IOException e = assertThrows(IOException.class, () -> ClientModFrameCodec.decodeFrame(truncated));
        assertTrue(e.getMessage().toLowerCase().contains("mismatch") || e.getMessage().toLowerCase().contains("length"));
    }

    @Test
    void largeBodyRoundTrips() throws Exception {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("blob", "y".repeat(100_000));
        byte[] frame = ClientModFrameCodec.encodeFrame(ClientModProtocol.SCRIPT_REGISTER, 0, 123, body);
        ClientModFrameCodec.Frame f = ClientModFrameCodec.decodeFrame(frame);
        assertEquals(100_000, ((String) f.body().get("blob")).length());
    }
}

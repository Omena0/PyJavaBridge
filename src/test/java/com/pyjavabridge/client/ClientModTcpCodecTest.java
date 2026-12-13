package com.pyjavabridge.client;

import org.junit.jupiter.api.Test;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ClientModTcpCodecTest {
    @Test
    void roundTripsNestedMessagePack() throws IOException {
        Map<String, Object> body = Map.of(
                "status", "ok",
                "n", 42,
                "nested", Map.of("list", List.of("a", 1, true), "bytes", new byte[]{1, 2, 3}));
        byte[] frame = ClientModTcpCodec.encode(ClientModProtocol.COMMAND_REQUEST, 7, 99, body);
        ClientModTcpCodec.Decoded decoded = ClientModTcpCodec.decode(frame);
        assertEquals(ClientModProtocol.TCP_PROTOCOL_VERSION, decoded.tcpVersion());
        assertEquals(ClientModProtocol.COMMAND_REQUEST, decoded.packetType());
        assertEquals(7, decoded.flags());
        assertEquals(99, decoded.requestId());
        assertEquals("ok", decoded.body().get("status"));
        assertEquals(42, ((Number) decoded.body().get("n")).intValue());
    }

    @Test
    void streamReadHandlesFragmentationAndMultipleFrames() throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] first = ClientModTcpCodec.encode(ClientModProtocol.HELLO, 0, 1, Map.of("protocol", 2));
        byte[] second = ClientModTcpCodec.encode(ClientModProtocol.HEARTBEAT, 0, 2, Map.of());
        out.write(first);
        out.write(second);
        ByteArrayInputStream in = new ByteArrayInputStream(out.toByteArray());
        assertArrayEquals(first, ClientModTcpCodec.readFrame(in));
        assertArrayEquals(second, ClientModTcpCodec.readFrame(in));
        assertNull(ClientModTcpCodec.readFrame(in));
    }

    @Test
    void readFrameHonoursConfiguredTotalFrameLimit() throws IOException {
        byte[] frame = ClientModTcpCodec.encode(
                ClientModProtocol.CUSTOM_DATA, 0, 1, Map.of("payload", "x".repeat(256)));
        assertThrows(IOException.class, () -> ClientModTcpCodec.readFrame(
                new ByteArrayInputStream(frame), ClientModTcpCodec.HEADER_BYTES + 32));
        assertArrayEquals(frame, ClientModTcpCodec.readFrame(
                new ByteArrayInputStream(frame), frame.length));
    }

    @Test
    void rejectsOversizedDeclaredStringBeforeAllocatingPayload() {
        byte[] malformed = new byte[] {
                (byte) 0xDB, 0x7F, (byte) 0xFF, (byte) 0xFF, (byte) 0xFF
        };
        assertThrows(IOException.class, () -> ClientModFrameCodec.decodeBody(malformed));
    }

    @Test
    void rejectsBadMagicVersionLengthsAndTruncation() throws IOException {
        byte[] good = ClientModTcpCodec.encode(ClientModProtocol.HELLO, 0, 1, Map.of("protocol", 2));
        byte[] badMagic = good.clone();
        badMagic[0] = 0;
        assertThrows(IOException.class, () -> ClientModTcpCodec.decode(badMagic));
        byte[] badVersion = good.clone();
        badVersion[2] = 1;
        assertThrows(IOException.class, () -> ClientModTcpCodec.decode(badVersion));
        byte[] badLength = good.clone();
        badLength[10] = 0x7F;
        assertThrows(IOException.class, () -> ClientModTcpCodec.decode(badLength));
        assertThrows(IOException.class, () -> ClientModTcpCodec.decode(new byte[3]));
        assertThrows(IOException.class, () -> ClientModTcpCodec.readFrame(new ByteArrayInputStream(new byte[]{0x50, 0x4A})));
    }
}

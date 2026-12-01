package com.pyjavabridge.client;

import org.junit.jupiter.api.Test;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.net.ServerSocket;
import java.net.Socket;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ClientModTcpServerTest {
    @Test
    void codecFramesStatusRoundTripOverRealSocketPairs() throws IOException, InterruptedException {
        try (ServerSocket listener = new ServerSocket(0)) {
            Thread server = new Thread(() -> {
                try (Socket accepted = listener.accept()) {
                    byte[] frame = ClientModTcpCodec.readFrame(accepted.getInputStream());
                    ClientModTcpCodec.Decoded decoded = ClientModTcpCodec.decode(frame);
                    assertEquals(ClientModProtocol.STATUS_REQUEST, decoded.packetType());
                    ByteArrayOutputStream reply = new ByteArrayOutputStream();
                    ClientModTcpCodec.writeFrame(reply, ClientModTcpCodec.encode(
                            ClientModProtocol.STATUS_RESPONSE, 0, decoded.requestId(),
                            Map.of("status", "ok", "protocol", 2, "online_players", 3)));
                    accepted.getOutputStream().write(reply.toByteArray());
                } catch (IOException ex) {
                    throw new RuntimeException(ex);
                }
            });
            server.start();
            try (Socket client = new Socket("127.0.0.1", listener.getLocalPort())) {
                ClientModTcpCodec.writeFrame(client.getOutputStream(), ClientModTcpCodec.encode(
                        ClientModProtocol.STATUS_REQUEST, 0, 7, Map.of("client", Map.of("version", "test"))));
                byte[] response = ClientModTcpCodec.readFrame(client.getInputStream());
                ClientModTcpCodec.Decoded decoded = ClientModTcpCodec.decode(response);
                assertEquals(ClientModProtocol.STATUS_RESPONSE, decoded.packetType());
                assertEquals(7, decoded.requestId());
                assertEquals(2, ((Number) decoded.body().get("protocol")).intValue());
                assertEquals(3, ((Number) decoded.body().get("online_players")).intValue());
            }
            server.join(5_000L);
            if (server.isAlive()) server.interrupt();
        }
    }

    @Test
    void readFrameReturnsNullOnCleanEof() throws IOException {
        assertTrue(ClientModTcpCodec.readFrame(new ByteArrayInputStream(new byte[0])) == null);
    }
}

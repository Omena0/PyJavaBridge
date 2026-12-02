package com.pyjavabridge.client;

import org.junit.jupiter.api.Test;

import java.io.IOException;

import static org.junit.jupiter.api.Assertions.assertThrows;

class ClientModFrameCodecTest {
    @Test
    void hugeDeclaredArrayIsRejectedWithoutAllocating() {
        byte[] body = {(byte) 0xdd, (byte) 0xff, (byte) 0xff, (byte) 0xff, (byte) 0xff};
        assertThrows(IOException.class, () -> ClientModFrameCodec.decodeBody(body));
    }

    @Test
    void hugeDeclaredMapAndBinaryAreRejected() {
        byte[] map = {(byte) 0xdf, (byte) 0x7f, (byte) 0xff, (byte) 0xff, (byte) 0xff};
        assertThrows(IOException.class, () -> ClientModFrameCodec.decodeBody(map));
        byte[] bin = {(byte) 0xc6, (byte) 0x7f, (byte) 0xff, (byte) 0xff, (byte) 0xff};
        assertThrows(IOException.class, () -> ClientModFrameCodec.decodeBody(bin));
    }

    @Test
    void deeplyNestedArraysAreRejected() {
        byte[] body = new byte[ClientModFrameCodec.MAX_DEPTH + 10];
        for (int i = 0; i < body.length - 1; i++) {
            body[i] = (byte) 0x91;
        }
        body[body.length - 1] = (byte) 0xc0;
        assertThrows(IOException.class, () -> ClientModFrameCodec.decodeBody(body));
    }
}

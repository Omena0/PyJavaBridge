package com.pyjavabridge.client;

public final class ClientModProtocol {
    private ClientModProtocol() { }

    public static final String CHANNEL = "pyjavabridge:client_mod";
    public static final int MAGIC = 0x504A;
    /** Logical packet protocol version (bodies), shared by v1 and v2 transports. */
    public static final int PROTOCOL_VERSION = 1;
    /** TCP transport protocol version. */
    public static final int TCP_PROTOCOL_VERSION = 2;
    public static final int TCP_DEFAULT_PORT_OFFSET = 1;

    public static final int HELLO = 0x01;
    public static final int HELLO_ACK = 0x02;
    public static final int COMMAND_REQUEST = 0x03;
    public static final int COMMAND_RESPONSE = 0x04;
    public static final int PERMISSION_REQUEST = 0x05;
    public static final int PERMISSION_DECISION = 0x06;
    public static final int SCRIPT_REGISTER = 0x07;
    public static final int SCRIPT_RESULT = 0x08;
    public static final int CUSTOM_DATA = 0x09;
    public static final int ERROR = 0x0A;
    public static final int HEARTBEAT = 0x0B;
    public static final int STATUS_REQUEST = 0x0C;
    public static final int STATUS_RESPONSE = 0x0D;
    public static final int SESSION_HELLO = 0x0E;
    public static final int SESSION_BIND = 0x0F;
    public static final int SCRIPT_MANIFEST = 0x10;
    public static final int SCRIPT_SOURCE_REQUEST = 0x11;
    public static final int RESOURCE_MANIFEST = 0x12;
    public static final int RESOURCE_REQUEST = 0x13;
    public static final int RESOURCE_DATA = 0x14;

    public static final int MAX_BODY_BYTES = 16_777_216;
}

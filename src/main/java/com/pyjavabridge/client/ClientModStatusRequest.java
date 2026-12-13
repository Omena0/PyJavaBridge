package com.pyjavabridge.client;

import java.util.Map;
import java.util.UUID;

/** Validation for the public TCP STATUS_REQUEST shape used by PJBClient. */
final class ClientModStatusRequest {
    private ClientModStatusRequest() { }

    static boolean isValid(Map<String, Object> request) {
        if (request == null || !(request.get("username") instanceof String)) return false;

        Object uuidValue = request.get("uuid");
        if (uuidValue != null) {
            if (!(uuidValue instanceof String uuidText) || uuidText.isBlank()) return false;
            try {
                UUID.fromString(uuidText);
            } catch (IllegalArgumentException invalidUuid) {
                return false;
            }
        }

        Object clientValue = request.get("client");
        if (!(clientValue instanceof Map<?, ?> client)) return false;

        Object protocolValue = client.get("protocol");
        if (!(protocolValue instanceof Number protocol)
                || protocol.intValue() != ClientModProtocol.TCP_PROTOCOL_VERSION) return false;

        Object versionValue = client.get("version");
        return versionValue instanceof String version && !version.isBlank();
    }
}

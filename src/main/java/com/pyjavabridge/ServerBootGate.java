package com.pyjavabridge;

final class ServerBootGate {
    private final boolean startupScript;
    private boolean delivered;

    ServerBootGate(boolean startupScript) {
        this.startupScript = startupScript;
    }

    synchronized boolean claimDelivery(boolean serverStartupComplete) {
        if (!startupScript || !serverStartupComplete || delivered) {
            return false;
        }
        delivered = true;
        return true;
    }
}

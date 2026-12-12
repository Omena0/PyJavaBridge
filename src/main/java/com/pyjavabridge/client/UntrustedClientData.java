package com.pyjavabridge.client;

/** Marks values received from a client as untrusted application data. */
public record UntrustedClientData(Object value) { }

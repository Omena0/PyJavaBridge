package com.pyjavabridge.client;

/**
 * Marks a value received from a client as untrusted application data.
 *
 * The Python bridge must not interpret reserved bridge-serialization keys
 * inside this value as object handles, UUIDs, or enum references.
 */
public record UntrustedClientData(Object value) { }
